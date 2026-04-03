/* DormSafe — Minimal JS for HTMX enhancement */

// Auto-dismiss flash messages after 5 seconds
document.addEventListener('DOMContentLoaded', function() {
    setTimeout(function() {
        document.querySelectorAll('#flash-container .alert').forEach(function(el) {
            el.style.transition = 'opacity 0.3s';
            el.style.opacity = '0';
            setTimeout(function() { el.remove(); }, 300);
        });
    }, 5000);
});

// Close modals on escape key
document.addEventListener('keydown', function(e) {
    if (e.key === 'Escape') {
        var modal = document.querySelector('.modal-overlay');
        if (modal) modal.remove();
    }
});

// Close modals on backdrop click
document.addEventListener('click', function(e) {
    if (e.target.classList.contains('modal-overlay')) {
        e.target.remove();
    }
});

// HTMX event handlers
document.addEventListener('htmx:afterRequest', function(evt) {
    // Auto-dismiss flash messages in OOB swaps
    setTimeout(function() {
        document.querySelectorAll('#flash-container .alert').forEach(function(el) {
            setTimeout(function() {
                el.style.transition = 'opacity 0.3s';
                el.style.opacity = '0';
                setTimeout(function() { el.remove(); }, 300);
            }, 5000);
        });
    }, 100);
});

// Handle 403/422/409 responses from HTMX
document.addEventListener('htmx:beforeSwap', function(evt) {
    // Allow 422, 403, 409 responses to swap content
    if (evt.detail.xhr.status === 422 || evt.detail.xhr.status === 403 || evt.detail.xhr.status === 409) {
        evt.detail.shouldSwap = true;
        evt.detail.isError = false;
    }
});

// Confirm dialogs for destructive actions
document.addEventListener('htmx:confirm', function(e) {
    if (e.target.hasAttribute('hx-confirm')) {
        e.preventDefault();
        var message = e.target.getAttribute('hx-confirm');
        if (confirm(message)) {
            e.detail.issueRequest();
        }
    }
});

// File upload preview
function previewFile(input, previewId) {
    var preview = document.getElementById(previewId);
    if (input.files && input.files[0]) {
        var reader = new FileReader();
        reader.onload = function(e) {
            preview.textContent = 'Selected: ' + input.files[0].name +
                ' (' + Math.round(input.files[0].size / 1024) + ' KB)';
        };
        reader.readAsDataURL(input.files[0]);
    }
}
