const product = document.querySelector('[data-product]');
const variantRows = product.querySelector('[data-variant-list]');
const variants = Array.from(variantRows.querySelectorAll('[data-variant]'), row => ({
  ...row.dataset,
  stock: Number(row.dataset.stock),
}));

if (variants.length) {
  const picker = product.querySelector('[data-picker]');
  const buy = product.querySelector('[data-buy]');
  const stockMessage = buy.querySelector('[data-stock-message]');
  const favoriteColor = product.querySelector('[data-favorite-color]');
  const buyForm = buy.querySelector('[data-buy-form]');
  const login = buy.querySelector('[data-login]');
  const colors = [...new Set(variants.map(variant => variant.color))];
  const sizes = [...new Set(variants.map(variant => variant.size))];
  const gallery = product.querySelector('[data-photo-gallery]');
  const photoFrame = product.querySelector('[data-photo-frame]');
  const mainPhoto = photoFrame.querySelector('img');
  const photoButtons = Array.from(gallery.querySelectorAll('[data-photo-color]'));
  let displayedColor;

  const mobile = product.querySelector('[data-mobile-buy]');
  const mobileSelection = mobile.querySelector('[data-mobile-selection]');
  const mobileSubmit = mobile.querySelector('[data-mobile-submit]');
  const requestedSize = new URLSearchParams(location.search).get('size');
  const requestedColor = new URLSearchParams(location.search).get('color');
  let selected = variants.find(variant => variant.color === requestedColor && variant.size === requestedSize)
    ?? variants.find(variant => variant.color === requestedColor && variant.stock > 0)
    ?? variants.find(variant => variant.stock > 0)
    ?? variants[0];

  function showPhoto(button) {
    mainPhoto.src = button.querySelector('img').src;
    mainPhoto.alt = button.getAttribute('aria-label');
    for (const photo of photoButtons) photo.setAttribute('aria-pressed', String(photo === button));
  }

  for (const button of photoButtons) button.addEventListener('click', () => showPhoto(button));

  function updateGallery(color) {
    if (!photoButtons.length || displayedColor === color) return;
    displayedColor = color;
    const first = photoButtons.find(button => button.dataset.photoColor === color);
    for (const button of photoButtons) button.hidden = button.dataset.photoColor !== color;
    gallery.hidden = !first;
    mainPhoto.hidden = !first;
    photoFrame.querySelector('.photo-placeholder')?.remove();
    if (first) {
      showPhoto(first);
    } else {
      const placeholder = document.createElement('span');
      placeholder.className = 'photo-placeholder';
      placeholder.textContent = 'Bu renk için fotoğraf eklenmedi.';
      photoFrame.append(placeholder);
    }
  }

  function addOptions(container, values, field, onSelect) {
    return values.map(value => {
      const label = document.createElement('label');
      label.className = 'product-option';
      const input = document.createElement('input');
      input.type = 'radio';
      input.name = field;
      input.value = value;
      input.addEventListener('change', () => onSelect(value));
      label.append(input);
      if (field === 'color') {
        const swatch = document.createElement('span');
        swatch.className = 'swatch';
        swatch.dataset.color = value.toLocaleLowerCase('tr');
        swatch.setAttribute('aria-hidden', 'true');
        label.append(swatch);
      }
      label.append(value);
      container.append(label);
      return input;
    });
  }

  const colorInputs = addOptions(picker.querySelector('[data-colors]'), colors, 'color', color => {
    const matching = variants.filter(variant => variant.color === color);
    selected = matching.find(variant => variant.size === selected.size && variant.stock > 0)
      ?? matching.find(variant => variant.stock > 0)
      ?? matching[0];
    updateSelection();
  });

  const sizeInputs = addOptions(picker.querySelector('[data-sizes]'), sizes, 'size', size => {
    selected = variants.find(variant => variant.color === selected.color && variant.size === size);
    updateSelection();
  });

  function updateSelection() {
    updateGallery(selected.color);
    if (favoriteColor) favoriteColor.value = selected.color;
    for (const input of colorInputs) input.checked = input.value === selected.color;
    for (const input of sizeInputs) {
      input.checked = input.value === selected.size;
      input.disabled = !variants.some(variant =>
        variant.color === selected.color && variant.size === input.value && variant.stock > 0);
    }

    const available = selected.stock > 0;
    mobileSelection.textContent = selected.color + ' / ' + selected.size + (available ? '' : ' · Tükendi');
    if (mobileSubmit) mobileSubmit.disabled = !available;
    stockMessage.textContent = available ? 'Stokta var · ' + selected.stock + ' adet' : 'Bu seçenekte stok yok';
    stockMessage.dataset.available = String(available);
    if (buyForm) {
      buyForm.action = selected.action;
      const quantity = buyForm.elements.quantity;
      quantity.max = selected.stock;
      quantity.value = available ? Math.min(Math.max(quantity.valueAsNumber || 1, 1), selected.stock) : 1;
      quantity.disabled = !available;
      buyForm.querySelector('button').disabled = !available;
    }
    if (login) login.hidden = !available;
  }

  updateSelection();
  variantRows.hidden = true;
  picker.hidden = false;
  buy.hidden = false;
  mobile.hidden = false;
}
