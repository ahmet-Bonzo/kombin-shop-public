const categoryFilter = document.querySelector('#f-category');
const sizeFilter = document.querySelector('#f-size');
const sizeLabel = document.querySelector('[data-size-label]');

function updateSizes() {
  const kind = categoryFilter.selectedOptions[0].dataset.kind;
  for (const option of sizeFilter.querySelectorAll('[data-kind]')) {
    const unavailable = Boolean(kind && option.dataset.kind !== kind);
    if (unavailable && option.selected) sizeFilter.value = '';
    option.hidden = unavailable;
    option.disabled = unavailable;
  }
  sizeLabel.textContent = kind === 'shoe' ? 'Numara (EU)' : kind === 'clothing' ? 'Beden' : 'Beden / Numara';
}
categoryFilter.addEventListener('change', updateSizes);
