(() => {
    const form = document.querySelector('.attendance-form');
    if (!form) return;
    const states = [...form.querySelectorAll('.attendance-state')];
    const progress = document.getElementById('attendance-progress');
    const update = () => {
        states.forEach(select => {
            select.dataset.estado = select.value;
            const note = select.closest('tr').querySelector('input[name$="-observacion"]');
            if (note) note.setAttribute('aria-required', String(select.value === 'justificada'));
        });
        const captured = states.filter(select => select.value !== 'pendiente').length;
        if (progress) progress.textContent = `${captured} de ${states.length} alumnos capturados`;
    };
    states.forEach(select => select.addEventListener('change', update));
    document.getElementById('mark-pending-present')?.addEventListener('click', () => {
        states.filter(select => select.value === 'pendiente').forEach(select => { select.value = 'presente'; });
        update();
    });
    update();
})();
