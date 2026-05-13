export function safeHtml(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll("\"", "&quot;")
    .replaceAll("'", "&#039;");
}

export function pickStatus(bin) {
  // Only ML model output should determine urgent/normal status.
  if (bin.ml_active && bin.ml_urgent) return "ml_urgent";
  return "normal";
}

export function statusTag(status) {
  const meta = (() => {
    switch (status) {
      case "ml_urgent":
        return { name: "Urgent", cls: "bad" };
      default:
        return { name: "Normal", cls: "good" };
    }
  })();
  return `<span class="tag ${meta.cls}"><span class="dot"></span>${safeHtml(meta.name)}</span>`;
}

