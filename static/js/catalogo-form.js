// Keep errors discoverable and prevent accidental repeated submissions.
(() => {
    const form = document.querySelector('.catalog-form');
    if (!form) return;
    const summary = document.getElementById('resumen-errores');
    if (summary) summary.focus();
    const button = form.querySelector('button[type="submit"]');
    const originalLabel = button.textContent;
    const initiallyDisabled = button.disabled;
    form.addEventListener('submit', () => {
        button.disabled = true;
        button.textContent = 'Guardando…';
    });
    window.addEventListener('pageshow', () => {
        button.disabled = initiallyDisabled;
        button.textContent = originalLabel;
    });
})();
