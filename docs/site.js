(() => {
  const nav = document.getElementById('site-nav');
  const menuToggle = document.getElementById('menu-toggle');
  const menuOverlay = document.getElementById('menu-overlay');
  const menuLinks = Array.from(document.querySelectorAll('.menu-link'));
  const menuTiles = Array.from(document.querySelectorAll('.menu-tile'));

  // 1. Adaptive light/dark navigation bar matching current viewport section
  const themedSections = Array.from(document.querySelectorAll('[data-theme]'));
  const updateNavTheme = () => {
    if (menuOverlay.classList.contains('is-open')) {
      nav.setAttribute('data-nav-theme', 'dark');
      return;
    }
    const probeY = 48;
    for (const sec of themedSections) {
      const rect = sec.getBoundingClientRect();
      if (rect.top <= probeY && rect.bottom > probeY) {
        nav.setAttribute('data-nav-theme', sec.getAttribute('data-theme') || 'light');
        break;
      }
    }
  };
  window.addEventListener('scroll', updateNavTheme, { passive: true });
  updateNavTheme();

  // 2. Full-screen 50/50 overlay navigation menu + preview tile hover sync
  const setMenuOpen = (open) => {
    menuOverlay.classList.toggle('is-open', open);
    menuToggle.classList.toggle('is-open', open);
    menuToggle.setAttribute('aria-expanded', String(open));
    menuOverlay.setAttribute('aria-hidden', String(!open));
    document.body.style.overflow = open ? 'hidden' : '';
    updateNavTheme();
  };

  menuToggle.addEventListener('click', () => {
    setMenuOpen(!menuOverlay.classList.contains('is-open'));
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && menuOverlay.classList.contains('is-open')) {
      setMenuOpen(false);
    }
  });

  menuLinks.forEach((link) => {
    link.addEventListener('mouseenter', () => {
      const target = link.dataset.target;
      const previewMap = {
        home: 'home',
        modes: 'modes',
        platforms: 'home',
        architecture: 'architecture',
        benchmarks: 'architecture',
        book: 'book',
      };
      const match = previewMap[target] || 'home';
      menuTiles.forEach((t) => t.classList.toggle('is-active', t.dataset.preview === match));
    });
    link.addEventListener('click', () => {
      menuLinks.forEach((l) => l.classList.remove('is-current'));
      link.classList.add('is-current');
      setMenuOpen(false);
    });
  });

  document.querySelectorAll('.menu-quick-link').forEach((el) => {
    el.addEventListener('click', () => setMenuOpen(false));
  });

  // 3. Interactive Quick Start Terminal Tabs + Copy
  const snippets = {
    desktop: {
      label: 's3-fly-desktop · macOS (Metal) / Linux (Vulkan) / Windows (DX11)',
      code: `# Clone and launch the native GPU-accelerated desktop app (zero Electron)
git clone https://github.com/samarthmahendraneu/s3-hive.git
cd s3-hive
cargo run --release -p s3-fly-desktop

# Or package installers directly:
./desktop/linux/build_linux_packages.sh      # Linux .deb + .tar.gz
./desktop/macos/build_macos_app.sh           # macOS S3-Hive.app
pwsh ./desktop/windows/build_windows_packages.ps1  # Windows .exe + .zip`,
    },
    docker: {
      label: 'docker-compose.yml · 5-Container RS(3,2) Localhost Cluster',
      code: `# Boot 5 independent erasure-coded nodes bound strictly to 127.0.0.1
docker compose up -d --build

# Open the built-in Web PWA on localhost:
open http://127.0.0.1:9101/ui

# Run the live 22-check chaos & hardening verification suite:
python3 scripts/docker_e2e_test.py`,
    },
    cli: {
      label: 'AWS CLI v2 · Restic · Rclone (SigV4 Auth Enforced by Default)',
      code: `export AWS_ACCESS_KEY_ID=s3hive-demo-access-key
export AWS_SECRET_ACCESS_KEY=s3hive-demo-secret-key

# Authentic AWS4-HMAC-SHA256 S3 API
aws --endpoint-url http://127.0.0.1:9101 s3 mb s3://family-cloud
aws --endpoint-url http://127.0.0.1:9101 s3 cp ./video.mp4 s3://family-cloud/video.mp4

# Restic encrypted snapshots directly into your Hive
restic -r s3:http://127.0.0.1:9101/family-cloud init
restic -r s3:http://127.0.0.1:9101/family-cloud backup ~/Documents`,
    },
    mobile: {
      label: 'Native Android (.apk) & iOS (.ipa) + 10-Second QR Device Linking',
      code: `# Build Android embedded Rust JNI (.so) + release APK
./android/scripts/create_release_keystore.sh   # 1-time permanent signing key
./android/scripts/build_android_jni.sh
cd android && gradle assembleRelease

# Link your phone to your Mac / Linux / Windows computer in 10 seconds:
# 1. Desktop -> Backup & Safety -> Show Pairing QR
# 2. Phone   -> Identity & Safety -> Scan Pairing QR (auto-migrates Private Lockbox!)`,
    },
  };

  const tabs = Array.from(document.querySelectorAll('.qs-tab'));
  const codeEl = document.getElementById('qs-code');
  const labelEl = document.getElementById('term-label');
  const copyBtn = document.getElementById('copy-code-btn');

  let activeKey = 'desktop';
  const renderTab = (key) => {
    activeKey = key;
    const item = snippets[key] || snippets.desktop;
    labelEl.textContent = item.label;
    codeEl.textContent = item.code;
    tabs.forEach((t) => {
      const on = t.dataset.tab === key;
      t.classList.toggle('is-active', on);
      t.setAttribute('aria-selected', String(on));
    });
  };

  tabs.forEach((t) => {
    t.addEventListener('click', () => renderTab(t.dataset.tab));
  });
  renderTab('desktop');

  copyBtn.addEventListener('click', async () => {
    const text = snippets[activeKey]?.code || '';
    try {
      await navigator.clipboard.writeText(text);
      copyBtn.textContent = 'COPIED';
      setTimeout(() => { copyBtn.textContent = 'COPY'; }, 1600);
    } catch {
      copyBtn.textContent = 'SELECT & COPY';
      setTimeout(() => { copyBtn.textContent = 'COPY'; }, 1600);
    }
  });
})();
