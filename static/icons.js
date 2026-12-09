(() => {
  const script = document.querySelector('script[data-lucide-root]');
  const root = script.dataset.lucideRoot;
  const actions = JSON.parse(document.getElementById('lucide-actions').textContent);
  const makeIcon = name => {
    const icon = document.createElement('span');
    icon.className = 'lucide-icon';
    icon.setAttribute('aria-hidden', 'true');
    icon.style.setProperty('--lucide-url', 'url("' + root + name + '.svg")');
    return icon;
  };
  document.querySelectorAll('[data-lucide]').forEach(node => node.prepend(makeIcon(node.dataset.lucide)));
  document.querySelectorAll('button, main a, .pager a').forEach(button => {
    if (button.querySelector('svg, .lucide-icon') || button.closest('.sidebar')) return;
    const label = button.textContent.trim().replace(/^[+＋]\s*|\s*[→←↓]$/g, '').trim();
    const name = actions[label];
    if (name) {
      if (name === 'plus') {
        for (const node of button.childNodes) {
          if (node.nodeType === Node.TEXT_NODE) node.textContent = node.textContent.replace(/^\s*[+＋]\s*/, '');
        }
      }
      if (button.tagName === 'A' && !button.classList.contains('button')) {
        button.classList.add('button', 'secondary');
      }
      button.prepend(makeIcon(name));
      button.classList.add('has-lucide');
    }
  });
  document.querySelectorAll('.password-toggle').forEach(button => {
    button.querySelector('svg')?.remove();
    const icon = makeIcon('eye');
    button.append(icon);
    new MutationObserver(() => {
      const name = button.getAttribute('aria-pressed') === 'true' ? 'eye-off' : 'eye';
      icon.style.setProperty('--lucide-url', 'url("' + root + name + '.svg")');
    }).observe(button, {attributes:true, attributeFilter:['aria-pressed']});
  });
})();
