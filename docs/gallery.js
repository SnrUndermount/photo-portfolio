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
  const ratio = photo => photo.width / photo.height;
  for (let i = 0; i < photos.length;) {
    const row = document.createElement('div');
    row.className = 'photo-row';
    const pair = i > 0 && photos[i + 1] && Math.min(ratio(photos[i]), ratio(photos[i + 1])) < 1
      && Math.max(ratio(photos[i]), ratio(photos[i + 1])) < 2;
    if (!pair && ratio(photos[i]) < 1) row.classList.add('portrait-alone');
    for (let end = i + (pair ? 2 : 1); i < end; i++) {
      const photo = photos[i];
      const at = i;
      const button = document.createElement('button');
      button.className = 'photo';
      button.type = 'button';
      button.style.setProperty('--share', ratio(photo));
      button.setAttribute('aria-label', `Открыть: ${photo.alt || `фотография ${at + 1}`}`);
      const tagged = at === 0 ? 'high' : 'auto';
      const image = new Image(photo.width, photo.height);
      image.alt = photo.alt || `Фотография ${at + 1}`;
      image.loading = at === 0 ? 'eager' : 'lazy';
      image.fetchPriority = tagged;
      image.decoding = at === 0 ? 'sync' : 'async';
      const base = `assets/photos/${photo.id}`;
      image.sizes = pair ? '(max-width: 720px) 96vw, 46vw' : '(max-width: 720px) 96vw, 74vw';
      image.srcset = `${base}-grid.webp ${photo.gridWidth}w${photo.largeWidth > photo.gridWidth ? `, ${base}-large.webp ${photo.largeWidth}w` : ''}`;
      image.src = `${base}-grid.webp`;
      button.append(image);
      button.addEventListener('click', () => {
        trigger = button;
        showPhoto(at);
        viewer.showModal();
        document.body.classList.add('viewing');
      });
      row.append(button);
    }
    gallery.append(row);
  }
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