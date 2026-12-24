// Copies text to the clipboard. Browsers only allow this during a click or key press.
// The copy happens synchronously, so it finishes even when the click also submits a
// form and the page navigates away; the async Clipboard API is the fallback.
function copyText(text) {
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
