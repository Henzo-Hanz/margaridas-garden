(function () {
  var bar = document.getElementById('consent-bar');
  var btn = document.getElementById('consent-accept');
  if (!bar || !btn) return;

  var pending = document.body.getAttribute('data-consent-pending') === 'true';
  if (pending) bar.classList.remove('hidden');

  btn.addEventListener('click', function () {
    var meta = document.querySelector('meta[name="csrf-token"]');
    var csrfToken = meta ? meta.getAttribute('content') : '';
    fetch('/api/accept-consent/', {
      method: 'POST',
      headers: {
        'X-CSRFToken': csrfToken,
        'X-Requested-With': 'XMLHttpRequest',
      },
    }).then(function (r) { return r.json(); }).then(function (data) {
      if (data.status === 'ok') bar.classList.add('hidden');
    }).catch(function () {});
  });
})();
