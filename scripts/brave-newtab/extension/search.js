const form = document.querySelector('form');
const status = document.querySelector('[role="status"]');

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const text = form.elements.query.value.trim();
  if (!text) return;

  status.hidden = true;
  try {
    const tab = await chrome.tabs.getCurrent();
    if (tab?.id === undefined) throw new Error('No new-tab page tab ID');
    await chrome.search.query({ text, tabId: tab.id });
  } catch {
    status.hidden = false;
  }
});
