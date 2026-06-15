document.addEventListener('DOMContentLoaded', function () {

  // --- Article cards: expand/collapse, mark read, star -----------------
  document.querySelectorAll('.article-card').forEach(function (card) {
    var id = card.dataset.articleId;
    var toggleBtn = card.querySelector('.article-toggle');
    var body = card.querySelector('.article-body');
    var readBtn = card.querySelector('.read-toggle');
    var starBtn = card.querySelector('.star-toggle');
    var unreadDot = card.querySelector('.unread-dot');

    if (toggleBtn && body) {
      toggleBtn.addEventListener('click', function () {
        var expanded = toggleBtn.getAttribute('aria-expanded') === 'true';

        if (!expanded && !body.dataset.loaded) {
          body.innerHTML = '<p class="muted">Loading…</p>';
          body.hidden = false;

          fetch('/api/article/' + id)
            .then(function (res) { return res.json(); })
            .then(function (data) {
              var meta = [];
              if (data.feed_title) meta.push(data.feed_title);
              if (data.published) meta.push(data.published);

              body.innerHTML =
                '<div class="article-content">' + data.content + '</div>' +
                '<p><a href="' + data.link + '" target="_blank" rel="noopener noreferrer">Open original ↗</a></p>';
              body.dataset.loaded = 'true';

              // The API marks the article as read on first open.
              if (!card.classList.contains('is-read')) {
                card.classList.add('is-read');
                if (readBtn) {
                  readBtn.textContent = 'Mark unread';
                  readBtn.setAttribute('aria-pressed', 'true');
                }
                if (unreadDot) {
                  unreadDot.remove();
                }
              }
            })
            .catch(function () {
              body.innerHTML = '<p class="muted">Could not load this article. Try "Open original" instead.</p>';
            });
        }

        body.hidden = expanded;
        toggleBtn.setAttribute('aria-expanded', String(!expanded));
      });
    }

    if (readBtn) {
      readBtn.addEventListener('click', function () {
        fetch('/article/' + id + '/toggle_read', { method: 'POST' })
          .then(function (res) { return res.json(); })
          .then(function (data) {
            card.classList.toggle('is-read', data.read);
            readBtn.textContent = data.read ? 'Mark unread' : 'Mark read';
            readBtn.setAttribute('aria-pressed', String(data.read));
            if (unreadDot) {
              unreadDot.style.display = data.read ? 'none' : '';
            }
          });
      });
    }

    if (starBtn) {
      starBtn.addEventListener('click', function () {
        fetch('/article/' + id + '/toggle_star', { method: 'POST' })
          .then(function (res) { return res.json(); })
          .then(function (data) {
            starBtn.classList.toggle('is-active', data.starred);
            starBtn.setAttribute('aria-pressed', String(data.starred));
            var label = starBtn.querySelector('.visually-hidden');
            if (label) {
              label.textContent = (data.starred ? 'Unsave' : 'Save') + ' this article';
            }
          });
      });
    }
  });

  // --- Refresh button: simple loading feedback --------------------------
  document.querySelectorAll('form[action$="refresh-all"], form[action$="refresh"]').forEach(function (form) {
    form.addEventListener('submit', function () {
      var btn = form.querySelector('button');
      if (btn) {
        btn.disabled = true;
        btn.textContent = 'Refreshing…';
      }
    });
  });

});
