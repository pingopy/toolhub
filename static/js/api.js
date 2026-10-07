import { AppError, GENERIC_MESSAGE, NETWORK_MESSAGE, errorFromResponse, parseJSON } from './errors.js';
import { sleep } from './utils.js';

export function xhrPost(url, formData, onUploadProgress, onUploadDone) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', url);
    xhr.responseType = 'text';
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onUploadProgress(Math.round((e.loaded / e.total) * 100));
    };
    xhr.upload.onload = () => onUploadDone && onUploadDone();
    xhr.onload = () => {
      const data = parseJSON(xhr.responseText);
      if (xhr.status >= 200 && xhr.status < 300 && data) resolve(data);
      else reject(errorFromResponse(xhr.status, data));
    };
    xhr.onerror = () => reject(new AppError(NETWORK_MESSAGE));
    xhr.ontimeout = () => reject(new AppError(NETWORK_MESSAGE));
    xhr.send(formData);
  });
}

export async function postJSON(url, body) {
  let res;
  try {
    res = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  } catch { throw new AppError(NETWORK_MESSAGE); }
  const data = parseJSON(await res.text());
  if (!res.ok || !data) throw errorFromResponse(res.status, data);
  return data;
}

export async function pollJob(jobId, onUpdate) {
  let failures = 0;
  for (;;) {
    await sleep(700);
    let res;
    try {
      res = await fetch(`/api/jobs/${encodeURIComponent(jobId)}`, { cache: 'no-store' });
      failures = 0;
    } catch {
      if (++failures >= 5) throw new AppError('Perdemos a conexão com o servidor durante o processamento. Tente novamente.');
      continue;
    }
    const job = parseJSON(await res.text());
    if (!res.ok || !job) throw errorFromResponse(res.status, job);
    if (job.status === 'error') throw new AppError(job.error || GENERIC_MESSAGE);
    onUpdate(job);
    if (job.status === 'done') return job;
  }
}
