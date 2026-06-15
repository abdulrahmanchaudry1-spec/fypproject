// RMS(OT) - Main JS
document.addEventListener('DOMContentLoaded', function() {
  // Mobile / narrow: off-canvas sidebar drawer
  const sidebar = document.getElementById('appSidebar');
  const sidebarToggle = document.getElementById('sidebarToggle');
  const sidebarBackdrop = document.getElementById('sidebarBackdrop');

  function setSidebarOpen(open) {
    document.body.classList.toggle('sidebar-open', open);
    if (sidebarToggle) {
      sidebarToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      sidebarToggle.setAttribute('aria-label', open ? 'Close navigation menu' : 'Open navigation menu');
    }
    if (sidebarBackdrop) sidebarBackdrop.setAttribute('aria-hidden', open ? 'false' : 'true');
  }

  function closeSidebar() { setSidebarOpen(false); }

  if (sidebarToggle) {
    sidebarToggle.addEventListener('click', function() {
      setSidebarOpen(!document.body.classList.contains('sidebar-open'));
    });
  }
  if (sidebarBackdrop) {
    sidebarBackdrop.addEventListener('click', closeSidebar);
  }
  document.addEventListener('keydown', function(e) {
    if (e.key === 'Escape') closeSidebar();
  });
  window.addEventListener('resize', function() {
    if (window.innerWidth > 992) closeSidebar();
  });
  if (sidebar) {
    sidebar.querySelectorAll('.nav-item, .nav-item-logout').forEach(function(link) {
      link.addEventListener('click', function() {
        if (window.innerWidth <= 992) closeSidebar();
      });
    });
  }

  // Sidebar: keep scroll position across full page navigations (only .sidebar-nav scrolls, not the document)
  const sidebarNav = document.querySelector('.sidebar-nav');
  if (sidebarNav) {
    try {
      var saved = sessionStorage.getItem('rms_sidebar_scroll');
      if (saved !== null && saved !== '') {
        sidebarNav.scrollTop = parseInt(saved, 10) || 0;
      }
    } catch (e) { /* ignore */ }
    var scrollSaveTimer;
    sidebarNav.addEventListener('scroll', function() {
      clearTimeout(scrollSaveTimer);
      scrollSaveTimer = setTimeout(function() {
        try {
          sessionStorage.setItem('rms_sidebar_scroll', String(sidebarNav.scrollTop));
        } catch (e) { /* ignore */ }
      }, 80);
    }, { passive: true });
    window.addEventListener('pagehide', function() {
      try {
        sessionStorage.setItem('rms_sidebar_scroll', String(sidebarNav.scrollTop));
      } catch (e) { /* ignore */ }
    });
  }

  // Sidebar filter
  const filter = document.getElementById('sidebarFilter');
  if (filter) {
    filter.addEventListener('input', function() {
      const q = this.value.toLowerCase().trim();
      document.querySelectorAll('.nav-category').forEach(function(cat) {
        const items = cat.querySelectorAll('.nav-item, .nav-item-logout, .nav-item-disabled');
        let visible = 0;
        items.forEach(function(item) {
          const text = item.textContent.toLowerCase();
          const show = !q || text.includes(q);
          item.style.display = show ? '' : 'none';
          if (show) visible++;
        });
        cat.style.display = visible ? '' : 'none';
      });
    });
  }

  function refreshRegisterBadge() {
    const badge = document.getElementById('registerStatus');
    if (!badge) return;
    fetch('/api/register-status')
      .then(r => r.json())
      .then(d => {
        const open = d.open === true || d.open === 'true';
        badge.textContent = open ? 'Register Open' : 'Register Closed';
        badge.className = 'status-badge ' + (open ? 'open' : 'closed');
      })
      .catch(() => { badge.textContent = 'Unknown'; });
  }
  window.refreshRegisterBadge = refreshRegisterBadge;
  refreshRegisterBadge();

  // Category collapse (optional)
  document.querySelectorAll('.category-header').forEach(function(btn) {
    btn.addEventListener('click', function() {
      const items = this.nextElementSibling;
      items.style.display = items.style.display === 'none' ? '' : 'none';
    });
  });
});
