(() => {
  const strings = JSON.parse(document.getElementById('job-strings').textContent);
  const target = document.getElementById('data-progress');
  const message = key => strings[key] || strings.data_failed;
  const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
  async function jsonResponse(response) {
    if (response.redirected || !response.headers.get('content-type')?.includes('application/json')) {
      throw new Error('job_relogin');
    }
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'data_failed');
    return data;
  }
  for (const form of document.querySelectorAll('.data-job')) {
    form.addEventListener('submit', async event => {
      event.preventDefault();
      const button = form.querySelector('button[type="submit"], button:not([type])');
      button.disabled = true;
      const row = document.createElement('div');
      row.className = 'data-progress-row';
      const text = document.createElement('span');
      const progress = document.createElement('progress');
      progress.setAttribute('aria-label', strings.job_running);
      text.textContent = `${message(form.elements.action.value)}: ${strings.job_running}`;
      row.append(text, progress); target.prepend(row);
      try {
        const data = await jsonResponse(await fetch(form.getAttribute('action'), {method:'POST', body:new FormData(form), credentials:'same-origin'}));
        form.closest('dialog')?.close();
        form.querySelector('input[type="password"]')?.setAttribute('value', '');
        if (form.elements.password) form.elements.password.value = '';
        while (true) {
          await pause(700);
          const job = await jsonResponse(await fetch(`/data/jobs/${data.id}/`, {credentials:'same-origin', cache:'no-store'}));
          if (job.status === 'failed') throw new Error(job.error);
          if (job.status !== 'completed') continue;
          text.textContent = `${message(form.elements.action.value)}: ${strings.job_completed}`;
          if ('added' in job.result) {
            text.textContent += ` · ${strings.added_records}: ${job.result.added} · ${strings.skipped_records}: ${job.result.skipped}`;
          }
          if (job.result.inventory_only) text.textContent += ` · ${strings.excluded_records}: ${job.result.excluded_records}`;
          if (job.download) {
            const link = document.createElement('a'); link.href = job.download; link.textContent = strings.download; row.append(link);
          }
          break;
        }
      } catch (error) {
        text.textContent = message(error.message); row.classList.add('error');
        if (error.message === 'job_relogin') {
          const link = document.createElement('a'); link.href = '/login/'; link.textContent = strings.login; row.append(link);
        }
      } finally {progress.remove(); button.disabled = false;}
    });
  }
})();
