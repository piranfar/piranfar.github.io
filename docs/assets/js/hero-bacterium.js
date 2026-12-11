/**
 * Homepage hero: lazy-loaded Three.js orbit of Acinetobacter-like GLB.
 * Requires an import map for `three` / `three/addons/` (see index.qmd).
 * Respects prefers-reduced-motion; pauses when off-screen or tab hidden.
 */
(function () {
  var MODEL_URL = 'assets/models/acinetobacter-baumannii.glb';

  var root = document.getElementById('hero-bacterium');
  var canvas = document.getElementById('hero-bacterium-canvas');
  if (!root || !canvas) return;

  var started = false;
  var disposed = false;
  var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  function supportsWebGL() {
    try {
      var test = document.createElement('canvas');
      return !!(window.WebGLRenderingContext &&
        (test.getContext('webgl') || test.getContext('experimental-webgl')));
    } catch (e) {
      return false;
    }
  }

  function start() {
    if (started || disposed) return;
    if (!supportsWebGL()) {
      root.classList.add('is-fallback');
      return;
    }
    started = true;

    Promise.all([
      import('three'),
      import('three/addons/loaders/GLTFLoader.js')
    ])
      .then(function (mods) {
        if (disposed) return;
        boot(mods[0], mods[1].GLTFLoader);
      })
      .catch(function (err) {
        console.warn('[hero-bacterium] failed to load Three.js', err);
        started = false;
        root.classList.add('is-fallback');
      });
  }

  function boot(THREE, GLTFLoader) {
    var renderer = new THREE.WebGLRenderer({
      canvas: canvas,
      antialias: true,
      alpha: true,
      powerPreference: 'high-performance'
    });
    renderer.setClearColor(0x000000, 0);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.35;

    var scene = new THREE.Scene();
    var camera = new THREE.PerspectiveCamera(36, 1, 0.1, 40);
    camera.position.set(0.15, 0.15, 2.85);

    var ambient = new THREE.AmbientLight(0xd7e3f0, 0.85);
    scene.add(ambient);

    var key = new THREE.DirectionalLight(0xffffff, 1.55);
    key.position.set(2.4, 1.8, 2.2);
    scene.add(key);

    var fill = new THREE.DirectionalLight(0x5eead4, 0.85);
    fill.position.set(-2.2, 0.4, 1.2);
    scene.add(fill);

    var rim = new THREE.DirectionalLight(0xfdba74, 0.55);
    rim.position.set(-0.6, 1.5, -2.4);
    scene.add(rim);

    var hemi = new THREE.HemisphereLight(0xb6f3e8, 0x0b1628, 0.55);
    scene.add(hemi);

    var bacterium = null;
    var visible = true;
    var pageVisible = !document.hidden;
    var raf = 0;
    var last = performance.now();
    var yaw = 0.35;

    function layoutModel() {
      if (!bacterium) return;
      var narrow = root.getBoundingClientRect().width < 720;
      bacterium.position.set(narrow ? 0.1 : 0.7, narrow ? 0.25 : 0, 0);
      camera.position.set(narrow ? 0 : 0.15, narrow ? 0.05 : 0.15, narrow ? 3.4 : 2.85);
      camera.lookAt(narrow ? 0.05 : 0.55, narrow ? 0.15 : 0, 0);
    }

    function resize() {
      var rect = root.getBoundingClientRect();
      var w = Math.max(1, Math.floor(rect.width));
      var h = Math.max(1, Math.floor(rect.height));
      var dpr = Math.min(window.devicePixelRatio || 1, 1.75);
      renderer.setPixelRatio(dpr);
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      layoutModel();
    }

    function frame(now) {
      raf = 0;
      if (disposed) return;
      var dt = Math.min(0.05, (now - last) / 1000);
      last = now;

      if (bacterium && !reduceMotion && visible && pageVisible) {
        yaw += dt * 0.22;
        bacterium.rotation.y = yaw;
        bacterium.rotation.x = Math.sin(now * 0.00035) * 0.08;
      }

      renderer.render(scene, camera);

      if (!reduceMotion && visible && pageVisible) {
        raf = requestAnimationFrame(frame);
      }
    }

    function requestFrame() {
      if (raf || disposed) return;
      last = performance.now();
      raf = requestAnimationFrame(frame);
    }

    var loader = new GLTFLoader();
    loader.load(
      MODEL_URL,
      function (gltf) {
        if (disposed) return;
        bacterium = gltf.scene;
        bacterium.traverse(function (obj) {
          if (obj.isMesh) {
            obj.castShadow = false;
            obj.receiveShadow = false;
            if (obj.material) {
              obj.material.envMapIntensity = 0.85;
              if (obj.material.color) obj.material.color.set('#2dd4bf');
              if ('emissive' in obj.material) {
                obj.material.emissive.set('#115e59');
                obj.material.emissiveIntensity = 0.45;
              }
              if ('roughness' in obj.material) obj.material.roughness = 0.35;
              obj.material.needsUpdate = true;
            }
          }
        });
        bacterium.scale.setScalar(1.35);
        bacterium.rotation.y = yaw;
        bacterium.rotation.z = 0.35;
        scene.add(bacterium);
        root.classList.add('is-ready');
        resize();
        renderer.render(scene, camera);
        if (!reduceMotion) requestFrame();
      },
      undefined,
      function (err) {
        console.warn('[hero-bacterium] GLB load failed', err);
        root.classList.add('is-fallback');
      }
    );

    var ro = new ResizeObserver(function () {
      resize();
      if (reduceMotion || !visible || !pageVisible) {
        renderer.render(scene, camera);
      } else {
        requestFrame();
      }
    });
    ro.observe(root);

    var io = new IntersectionObserver(
      function (entries) {
        visible = entries.some(function (e) { return e.isIntersecting; });
        if (visible && !reduceMotion && pageVisible) requestFrame();
      },
      { threshold: 0.05 }
    );
    io.observe(root);

    document.addEventListener('visibilitychange', function () {
      pageVisible = !document.hidden;
      if (pageVisible && visible && !reduceMotion) requestFrame();
    });

    window.addEventListener('pagehide', function () {
      disposed = true;
      if (raf) cancelAnimationFrame(raf);
      ro.disconnect();
      io.disconnect();
      renderer.dispose();
    }, { once: true });
  }

  function scheduleStart() {
    if ('requestIdleCallback' in window) {
      requestIdleCallback(function () { start(); }, { timeout: 1200 });
    } else {
      setTimeout(start, 120);
    }
  }

  function init() {
    // Always arm a timeout so headless / odd IO timing still boots the hero
    var armed = false;
    function arm() {
      if (armed) return;
      armed = true;
      scheduleStart();
    }

    if (!('IntersectionObserver' in window)) {
      arm();
      return;
    }

    var bootIO = new IntersectionObserver(
      function (entries) {
        if (entries.some(function (e) { return e.isIntersecting; })) {
          bootIO.disconnect();
          arm();
        }
      },
      { rootMargin: '120px', threshold: 0.01 }
    );
    bootIO.observe(root);
    setTimeout(arm, 800);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
