'use strict';

const photos = window.portfolioPhotos;
const gallery = document.querySelector('#gallery');
const viewer = document.querySelector('#viewer');
const large = document.querySelector('#large-photo');
const position = viewer.querySelector('.viewer-position');
const count = document.querySelector('#photo-count');
const formatter = new Intl.PluralRules('ru');
const labels = {one: 'кадр', few: 'кадра', many: 'кадров', other: 'кадра'};
let index = 0;
let trigger;

function showPhoto(at) {
  index = (at + photos.length) % photos.length;
  const photo = photos[index];
  large.width = photo.width;
  large.height = photo.height;
  large.alt = photo.alt || `Фотография ${index + 1}`;
  large.src = `assets/photos/${photo.id}-large.webp`;
  position.textContent = `${String(index + 1).padStart(2, '0')} / ${photos.length}`;
}

function render() {
  count.textContent = `${photos.length} ${labels[formatter.select(photos.length)]}`;
  const buttons = photos.map((photo, at) => {
    const button = document.createElement('button');
    button.className = 'photo';
    button.type = 'button';
    button.style.setProperty('--share', photo.width / photo.height);
    button.setAttribute('aria-label', `Открыть: ${photo.alt || `фотография ${at + 1}`}`);
    const image = new Image(photo.width, photo.height);
    image.alt = photo.alt || `Фотография ${at + 1}`;
    image.loading = at < 5 ? 'eager' : 'lazy';
    image.fetchPriority = at === 0 ? 'high' : 'auto';
    image.decoding = 'async';
    image.src = `assets/photos/${photo.id}-grid.webp`;
    button.append(image);
    button.addEventListener('click', () => {
      trigger = button;
      showPhoto(at);
      viewer.showModal();
      document.body.classList.add('viewing');
    });
    return button;
  });

  let columns;
  function layout() {
    const next = Number(getComputedStyle(gallery).getPropertyValue('--columns')) || 1;
    if (next === columns) return;
    columns = next;
    const focused = document.activeElement?.closest('.photo');
    const rows = document.createDocumentFragment();
    for (let i = 0; i < buttons.length; i += columns) {
      const row = document.createElement('div');
      row.className = 'photo-row';
      row.classList.toggle('partial', buttons.length - i < columns);
      row.append(...buttons.slice(i, i + columns));
      rows.append(row);
    }
    gallery.replaceChildren(rows);
    focused?.focus({preventScroll: true});
  }
  layout();
  window.addEventListener('resize', layout);
}

function closeViewer() {
  viewer.close();
  document.body.classList.remove('viewing');
  trigger?.focus({preventScroll: true});
}

viewer.querySelector('.viewer-close').addEventListener('click', closeViewer);
viewer.querySelector('.viewer-prev').addEventListener('click', () => showPhoto(index - 1));
viewer.querySelector('.viewer-next').addEventListener('click', () => showPhoto(index + 1));
viewer.addEventListener('cancel', event => {
  event.preventDefault();
  closeViewer();
});
viewer.addEventListener('click', event => {
  if (event.target === viewer || event.target === large.parentElement) closeViewer();
});
viewer.addEventListener('keydown', event => {
  if (!['ArrowLeft', 'ArrowRight'].includes(event.key)) return;
  event.preventDefault();
  showPhoto(index + (event.key === 'ArrowLeft' ? -1 : 1));
});
let touchStart;
viewer.addEventListener('touchstart', event => {
  if (event.target.closest('button')) return;
  const point = event.touches[0];
  touchStart = [point.clientX, point.clientY];
}, {passive: true});
viewer.addEventListener('touchend', event => {
  if (!touchStart) return;
  const point = event.changedTouches[0];
  const [x, y] = touchStart;
  touchStart = undefined;
  if (Math.abs(point.clientX - x) > 55 && Math.abs(point.clientY - y) < 70) showPhoto(index + (point.clientX < x ? 1 : -1));
}, {passive: true});
viewer.addEventListener('touchcancel', () => { touchStart = undefined; }, {passive: true});

if (Array.isArray(photos)) render();