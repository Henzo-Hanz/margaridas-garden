  function navigateTo(path) {
    window.location.href = path;
  }

  function logout() {
    var csrf = document.cookie.split('; ').find(function(c) { return c.startsWith('csrftoken='); });
    csrf = csrf ? csrf.split('=')[1] : '';
    fetch('/logout/', {
      method: 'POST',
      headers: { 'X-CSRFToken': csrf },
      credentials: 'same-origin',
    }).finally(function() {
      window.location.href = '/';
    });
  }