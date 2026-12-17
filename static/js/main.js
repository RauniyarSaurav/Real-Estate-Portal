(function () {
  var csrf = (document.querySelector('meta[name="csrf-token"]') || {}).content || '';

  // Favourite (heart) toggle
  document.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-fav]');
    if (!btn) return;
    e.preventDefault();
    fetch('/favourite/' + btn.dataset.fav, { method: 'POST', headers: { 'X-CSRF-Token': csrf } })
      .then(function (res) {
        if (res.status === 401) {
          return res.json().then(function (d) { window.location.href = d.login_url; return null; });
        }
        return res.json();
      })
      .then(function (d) {
        if (!d) return;
        var id = btn.dataset.fav;
        document.querySelectorAll('[data-fav="' + id + '"]').forEach(function (b) {
          b.classList.toggle('on', d.favourited);
          var label = b.querySelector('.fav-label');
          if (label) label.textContent = d.favourited ? 'Saved' : 'Save';
        });
        var badge = document.getElementById('fav-count');
        if (badge) badge.textContent = d.count;
        // On the favourites page, remove the card when un-saved
        var grid = document.getElementById('fav-grid');
        if (grid && !d.favourited) {
          var card = btn.closest('.card');
          if (card) card.remove();
          if (!grid.children.length) {
            grid.classList.add('hidden');
            var empty = document.getElementById('fav-empty');
            if (empty) empty.classList.remove('hidden');
          }
        }
      });
  });

  // Reveal owner phone number
  document.querySelectorAll('[data-reveal]').forEach(function (b) {
    b.addEventListener('click', function () {
      var phone = b.dataset.reveal;
      var a = document.createElement('a');
      a.href = 'tel:' + phone;
      a.className = 'btn btn-primary block';
      a.textContent = '📞 ' + phone;
      b.replaceWith(a);
    });
  });

  // Confirm before destructive admin actions
  document.querySelectorAll('form[data-confirm]').forEach(function (f) {
    f.addEventListener('submit', function (e) {
      if (!window.confirm(f.dataset.confirm)) e.preventDefault();
    });
  });

  // Dismiss flash messages
  document.querySelectorAll('.flash-x').forEach(function (x) {
    x.addEventListener('click', function () { x.parentElement.remove(); });
  });

  // Image preview in admin form
  var input = document.getElementById('image-input');
  var preview = document.getElementById('img-preview');
  if (input && preview) {
    input.addEventListener('change', function () {
      if (input.files && input.files[0]) preview.src = URL.createObjectURL(input.files[0]);
    });
  }
})();
