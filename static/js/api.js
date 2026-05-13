export async function apiGet(path) {
  const res = await fetch(path, { headers: { "Accept": "application/json" } });
  if (!res.ok) {
    const txt = await res.text().catch(() => "");
    throw new Error(`API ${res.status}: ${txt || res.statusText}`);
  }
  return await res.json();
}

export function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

