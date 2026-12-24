// "Add multiple users" admin page: copies all the credentials when Create accounts is
// clicked (before the page navigates away), and again from the results page's button.
document.addEventListener('submit', function (e) {
    if (e.target.id !== 'bulk-create') return;
    copyText(document.getElementById('bulk-credentials').value);  // copy_text.js
});

document.addEventListener('click', function (e) {
    var button = e.target.closest('#bulk-copy-again');
    if (!button) return;
    var status = document.getElementById('bulk-copy-status');
    if (copyText(document.getElementById('bulk-credentials').value)) {
        status.textContent = 'Copied';
        clearTimeout(status.hideTimer);
        status.hideTimer = setTimeout(function () { status.textContent = ''; }, 2500);
    }
});
