// Admin "Generate another" button: fills both password fields with the next of the
// passwords the server generated for this page (ui/passwords.py), so the algorithm
// lives in one place.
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
});
