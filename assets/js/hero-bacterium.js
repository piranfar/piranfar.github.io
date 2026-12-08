/**
 * Homepage hero: lazy-loaded Three.js orbit of Acinetobacter-like GLB.
 * Respects prefers-reduced-motion; pauses when off-screen or tab hidden.
 */
(function () {
  var MODEL_URL = 'assets/models/acinetobacter-baumannii.glb';
  var THREE_URL = 'https://cdn.jsdelivr.net/npm/three@0.167.1/build/three.module.js';
  var LOADER_URL = 'https://cdn.jsdelivr.net/npm/three@0.167.1/examples/jsm/loaders/GLTFLoader.js';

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

  function loadModule(url) {
    return import(url);
  }

  function start() {
    if (started || disposed) return;
    if (!supportsWebGL()) {
      root.classList.add('is-fallback');
      return;
    }
    started = true;

    Promise.all([loadModule(THREE_URL), loadModule(LOADER_URL)])
      .then(function (mods) {
        if (disposed) return;
        var THREE = mods[0];
        var GLTFLoader = mods[1].GLTFLoader;
        boot(THREE, GLTFLoader);
      })
      .catch(function () {
        started = false;
        root.classList.add('is-fallback');
      });
  }

  function boot(THREE, GLTFLoader) {
    var renderer = new THREE.WebGLRenderer({
      canvas: canvas,
      antialias: true,
      alpha: true,
      powerPreference: 'low-power'
    });
    renderer.setClearColor(0x000000, 0);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.05;

    var scene = new THREE.Scene();
    var camera = new THREE.PerspectiveCamera(36, 1, 0.1, 40);
    camera.position.set(0.35, 0.2, 3.2);

    // Soft key / fill / rim — no harsh specular punch
    var ambient = new THREE.AmbientLight(0xb8c4d6, 0.55);
    scene.add(ambient);

    var key = new THREE.DirectionalLight(0xffffff, 1.05);
    key.position.set(2.4, 1.8, 2.2);
    scene.add(key);

    var fill = new THREE.DirectionalLight(0x14b8a6, 0.45);
    fill.position.set(-2.2, 0.4, 1.2);
    scene.add(fill);

    var rim = new THREE.DirectionalLight(0xf97316, 0.28);
    rim.position.set(-0.6, 1.5, -2.4);
    scene.add(rim);

    var bacterium = null;
    var visible = true;
    var pageVisible = !document.hidden;
    var raf = 0;
    var last = performance.now();
    var yaw = 0.35;

    function layoutModel() {
      if (!bacterium) return;
      var narrow = root.getBoundingClientRect().width < 720;
      bacterium.position.set(narrow ? 0.15 : 0.95, narrow ? 0.35 : -0.05, 0);
      camera.position.set(narrow ? 0 : 0.35, narrow ? 0.05 : 0.2, narrow ? 3.6 : 3.2);
      camera.lookAt(narrow ? 0.05 : 0.45, narrow ? 0.2 : 0, 0);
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
              obj.material.envMapIntensity = 0.6;
            }
          }
        });
        bacterium.rotation.y = yaw;
        bacterium.rotation.z = 0.35;
        scene.add(bacterium);
        root.classList.add('is-ready');
        resize();
        renderer.render(scene, camera);
        if (!reduceMotion) requestFrame();
      },
      undefined,
      function () {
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

  function init() {
    if (!('IntersectionObserver' in window)) {
      start();
      return;
    }
    var bootIO = new IntersectionObserver(
      function (entries) {
        if (entries.some(function (e) { return e.isIntersecting; })) {
          bootIO.disconnect();
          // Defer past first paint
          if ('requestIdleCallback' in window) {
            requestIdleCallback(function () { start(); }, { timeout: 1200 });
          } else {
            setTimeout(start, 120);
          }
        }
      },
      { rootMargin: '120px', threshold: 0.01 }
    );
    bootIO.observe(root);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
