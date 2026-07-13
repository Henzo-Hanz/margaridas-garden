function logout() {
  var meta = document.querySelector('meta[name="csrf-token"]');
  fetch('/logout/', {
    method: 'POST',
    headers: { 'X-CSRFToken': meta ? meta.getAttribute('content') : '' },
    credentials: 'same-origin',
  }).finally(function() {
    window.location.href = '/';
  });
}
