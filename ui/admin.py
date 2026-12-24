from django import forms
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import AdminPasswordChangeForm, AdminUserCreationForm
from django.contrib import messages
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import redirect, render
from django.urls import path, reverse
from django.utils.html import format_html
from . import bulk_accounts, telegram
from .models import QueuedMessage, UserProfile
from .passwords import generate_password

# Passwords offered per page by the "Generate another" button
GENERATED_PASSWORDS_PER_PAGE = 20


class GeneratedPasswordMixin:
    """Fills both password fields with a generated password, shown as plain text so the
    admin can copy it for the student, plus a button that swaps in another one."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        passwords = [generate_password() for _ in range(GENERATED_PASSWORDS_PER_PAGE)]
        for name in ('password1', 'password2'):
            field = self.fields[name]
            field.widget = forms.TextInput(attrs={'autocomplete': 'off', 'spellcheck': 'false'})
            field.initial = passwords[0]
        # The change-password page knows the account; the add page reads the Username field
        user = getattr(self, 'user', None)
        self.fields['password1'].help_text = format_html(
            '{}<p><button type="button" class="button generate-password" data-passwords="{}" data-login="{}">'
            'Generate another</button> <span class="generate-password-status" role="status"></span></p>',
            self.fields['password1'].help_text, ' '.join(passwords), user.get_username() if user else '',
        )

    class Media:
        js = ('js/copy_text.js', 'js/password_generator.js')


class UserCreationFormWithPassword(GeneratedPasswordMixin, AdminUserCreationForm):
    pass


class PasswordChangeFormWithPassword(GeneratedPasswordMixin, AdminPasswordChangeForm):
    pass


class ActiveFilter(admin.SimpleListFilter):
    """"Active" filter that shows only active users until another choice is
    picked. Django's own filters always start on "All", so "All" is an
    explicit choice here and no choice means "Yes"."""

    title = 'active'
    parameter_name = 'active'
    field = 'is_active'

    def lookups(self, request, model_admin):
        return (('yes', 'Yes'), ('no', 'No'), ('all', 'All'))

    def queryset(self, request, queryset):
        value = self.value() or 'yes'
        if value == 'all':
            return queryset
        return queryset.filter(**{self.field: value == 'yes'})

    def choices(self, changelist):
        # Like SimpleListFilter.choices, minus its built-in "All" (which
        # would select nothing, i.e. our "Yes" default), keeping the counts
        # shown by "Show counts"
        current = self.value() or 'yes'
        counts = self.get_facet_queryset(changelist) if changelist.add_facets else None
        for i, (lookup, title) in enumerate(self.lookup_choices):
            if counts is not None:
                title = f"{title} ({counts.get(f'{i}__c', '-')})"
            yield {
                'selected': current == lookup,
                'query_string': changelist.get_query_string({self.parameter_name: lookup}),
                'display': title,
            }


class ProfileActiveFilter(ActiveFilter):
    field = 'user__is_active'


# Django's user list, plus a sortable "Date joined" column and a date bar for
# narrowing it down by when users were created. Opens newest first, showing
# only active users.
# "View site" in the admin header goes straight to the student dashboard
admin.site.site_url = '/dashboard/'

admin.site.unregister(User)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = BaseUserAdmin.list_display + ('date_joined',)
    list_filter = ('is_staff', 'is_superuser', ActiveFilter, 'groups')
    date_hierarchy = 'date_joined'
    ordering = ('-date_joined',)
    add_form = UserCreationFormWithPassword
    change_password_form = PasswordChangeFormWithPassword

    def get_urls(self):
        return [
            path('bulk-add/', self.admin_site.admin_view(self.bulk_add_view), name='auth_user_bulk_add'),
        ] + super().get_urls()

    def bulk_add_view(self, request):
        """Add multiple users: preview accountNN logins with generated passwords, then create them."""
        if not self.has_add_permission(request):
            raise PermissionDenied
        context = {**self.admin_site.each_context(request), 'title': 'Add multiple users',
                   'opts': self.model._meta, 'max_accounts': bulk_accounts.MAX_ACCOUNTS}

        if request.method == 'POST':
            accounts = list(zip(request.POST.getlist('login'), request.POST.getlist('password')))
            try:
                users = bulk_accounts.create_accounts(accounts)
            except ValidationError as err:
                messages.error(request, ' '.join(err.messages))
                return redirect(f"{reverse('admin:auth_user_bulk_add')}?count={len(accounts) or 10}")
            for user in users:
                self.log_addition(request, user, [{'added': {}}])
            context.update(created=accounts, credentials=bulk_accounts.credentials_text(accounts))
            return render(request, 'admin/auth/user/bulk_add.html', context)

        try:
            count = int(request.GET.get('count', 10))
        except ValueError:
            count = 10
        count = min(max(count, 1), bulk_accounts.MAX_ACCOUNTS)
        accounts = bulk_accounts.preview(count)
        context.update(count=count, accounts=accounts, credentials=bulk_accounts.credentials_text(accounts))
        return render(request, 'admin/auth/user/bulk_add.html', context)


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'full_name', 'test_center_address', 'telegram_connected', 'start_code', 'date_joined')
    list_select_related = ('user',)
    # Same filters, date bar, search and defaults as the Users page, applied to
    # each profile's account (search also covers the profile's name and Telegram chat)
    list_filter = ('user__is_staff', 'user__is_superuser', ProfileActiveFilter, 'user__groups')
    date_hierarchy = 'user__date_joined'
    ordering = ('-user__date_joined',)
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'user__email',
                     'full_name', 'telegram_chat_name')
    # contact_email is no longer used; it's kept read-only so old values aren't lost
    readonly_fields = ('telegram_chat_id', 'telegram_chat_name', 'telegram_connect_link', 'tutor_finished_at',
                       'contact_email')
    exclude = ('telegram_link_token',)

    @admin.display(description='Date joined', ordering='user__date_joined')
    def date_joined(self, profile):
        return profile.user.date_joined

    @admin.display(description='Telegram', boolean=True, ordering='telegram_chat_id')
    def telegram_connected(self, profile):
        return profile.telegram_chat_id is not None

    @admin.display(description='Telegram connect link')
    def telegram_connect_link(self, profile):
        # Whoever opens it and presses Start gets this student's messages
        if not profile.pk:
            return '-'
        return telegram.connect_link(profile) or 'Set TELEGRAM_BOT_USERNAME to show the link'


@admin.register(QueuedMessage)
class QueuedMessageAdmin(admin.ModelAdmin):
    list_display = ('category', 'user', 'chat_id', 'status', 'attempts', 'delay', 'created_at', 'sent_at')
    list_filter = ('status', 'category')
    list_select_related = ('user',)
    readonly_fields = ('created_at', 'sent_at', 'claimed_at', 'last_error')

    @admin.display(description='Delay')
    def delay(self, message):
        """Seconds from queued to delivered; the cause of a long one is in Attempts and Last error."""
        if not message.sent_at:
            return '-'
        return f'{(message.sent_at - message.created_at).total_seconds():.1f} s'
