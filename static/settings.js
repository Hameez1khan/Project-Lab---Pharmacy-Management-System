document.querySelectorAll('.password-toggle').forEach(button => {
  button.addEventListener('click', () => {
    const input = document.getElementById(button.dataset.input);
    const visible = input.type === 'password';
    input.type = visible ? 'text' : 'password';
    const labels = document.querySelector('script[src*="settings.js"]');
    const label = visible ? labels.dataset.hide : labels.dataset.show;
    button.setAttribute('aria-pressed', String(visible));
    button.setAttribute('aria-label', label);
    button.title = label;
  });
});
