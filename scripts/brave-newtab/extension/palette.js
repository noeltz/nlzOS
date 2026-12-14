function applySurface(color) {
  document.documentElement.style.backgroundColor =
    typeof color === 'string' && /^#[0-9a-f]{6}$/i.test(color) ? color : '';
}

let receivedUpdate = false;
chrome.storage.onChanged.addListener((changes, area) => {
  if (area !== 'managed' || !changes.SurfaceColor) return;
  receivedUpdate = true;
  applySurface(changes.SurfaceColor.newValue);
});

chrome.storage.managed.get('SurfaceColor').then(({ SurfaceColor }) => {
  if (!receivedUpdate) applySurface(SurfaceColor);
}).catch((error) => console.warn('Could not read the managed new-tab color:', error));
