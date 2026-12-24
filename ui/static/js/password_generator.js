// Admin password fields (ui/admin.py, GeneratedPasswordMixin):
// - "Generate another" fills both password fields with the next of the passwords the
//   server generated for this page (ui/passwords.py), so the algorithm lives in one place.
// - The login and password are copied to the clipboard as "login\npassword" when the
//   button is clicked and when the form is saved. Browsers only allow copying during a
//   click or key press, so it can't happen when the page opens.

function passwordFormLogin(form) {
    var username = form.querySelector('input[name="username"]');
    if (username) return username.value.trim();
    var button = form.querySelector('.generate-password');
    return button ? button.dataset.login : '';
}

function copyLoginAndPassword(form) {
    var password = form.querySelector('input[name="password1"]');
    if (!password || !password.value) return false;
    var text = passwordFormLogin(form) + '\n' + password.value;
    // Copied synchronously, so it finishes before Save navigates away
    var area = document.createElement('textarea');
    area.value = text;
    area.setAttribute('readonly', '');
    area.style.position = 'fixed';
    area.style.opacity = '0';
    document.body.appendChild(area);
    area.select();
    var copied = false;
    try { copied = document.execCommand('copy'); } catch (err) { copied = false; }
    area.remove();
    if (!copied && navigator.clipboard) {
        navigator.clipboard.writeText(text).catch(function () {});
        copied = true;
    }
    return copied;
}

document.addEventListener('click', function (e) {
    var button = e.target.closest('.generate-password');
    if (!button) return;
    e.preventDefault();
    var passwords = button.dataset.passwords.split(' ');
    var next = (parseInt(button.dataset.index || '0', 10) + 1) % passwords.length;
    button.dataset.index = String(next);
    var form = button.closest('form');
    ['password1', 'password2'].forEach(function (name) {
        var field = form.querySelector('input[name="' + name + '"]');
        if (field) field.value = passwords[next];
    });
    var status = form.querySelector('.generate-password-status');
    if (status && copyLoginAndPassword(form)) {
        status.textContent = 'Copied login and password';
        clearTimeout(status.hideTimer);
        status.hideTimer = setTimeout(function () { status.textContent = ''; }, 2500);
    }
});

document.addEventListener('submit', function (e) {
    var form = e.target;
    if (!form.querySelector('.generate-password')) return;
    // Nothing to copy when "Password-based authentication" is set to Disabled
    var usable = form.querySelector('input[name="usable_password"]:checked');
    if (usable && usable.value === 'false') return;
    copyLoginAndPassword(form);
});
