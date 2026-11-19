/**
 * app.js - Spatial 3D Telemetry Core & Tactile Dashboard Controller v3.2
 * Full Interactive Pipeline:
 * DOM Click Events -> JavaScript -> pywebview js_api Bridge -> Python Playwright Worker
 */

(function () {
  'use strict';

  // State Management
  const State = {
    coreMode: 'IDLE', // IDLE | SCANNING | VIDEO | DOCUMENT | QUIZ | COMPLETED | PAUSED
    isRunning: false,
    isPaused: false,
    lpProgress: 0.0,
    coursesDone: 0,
    lecturesDone: 0,
    currentCourse: '--',
    currentSection: '--',
    currentLecture: '--',
    systemStatus: 'INITIALIZING ENGINE',
    bridgeReady: false
  };

  // DOM Elements Cache
  let DOM = {};

  function cacheDOM() {
    DOM = {
      canvas: document.getElementById('core-canvas'),
      canvasContainer: document.getElementById('three-container'),
      systemLed: document.getElementById('system-led'),
      systemStatusText: document.getElementById('system-status-text'),
      coreStateBadge: document.getElementById('core-state-badge'),
      hudBadge: document.getElementById('hud-badge'),
      hudCourse: document.getElementById('hud-course-name'),
      hudSection: document.getElementById('hud-section-name'),
      hudLecture: document.getElementById('hud-lecture-name'),
      lpProgressBar: document.getElementById('lp-progress-bar'),
      lpProgressPct: document.getElementById('lp-progress-pct'),
      statCourses: document.getElementById('stat-courses-done'),
      statLectures: document.getElementById('stat-lectures-done'),
      statEngineState: document.getElementById('stat-engine-state'),
      terminalView: document.getElementById('terminal-view'),
      lpUrlInput: document.getElementById('lp-url-input'),
      btnOpenBrowser: document.getElementById('btn-open-browser'),
      btnStart: document.getElementById('btn-start'),
      btnPause: document.getElementById('btn-pause'),
      btnStop: document.getElementById('btn-stop'),
      textPause: document.getElementById('text-pause'),
      btnPaste: document.getElementById('btn-paste'),
      btnCopyLog: document.getElementById('btn-copy-log'),
      btnClearLog: document.getElementById('btn-clear-log')
    };
  }

  // =========================================================================
  // FIX 2: GLOBAL LOGGING SYSTEM (EXPOSED TO WINDOW FOR PYTHON EVALUATE_JS)
  // =========================================================================
  function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  }

  window.logToTerminal = function (tag, status, message) {
    const terminal = document.getElementById('terminal-view') || (DOM && DOM.terminalView);
    if (!terminal) return;

    const entry = document.createElement('div');
    entry.className = 'log-entry';

    const now = new Date();
    const timeStr = `[${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}:${String(now.getSeconds()).padStart(2, '0')}]`;

    const levelClass = (status || 'info').toLowerCase();
    const statusBadge = (status || 'INFO').toUpperCase();
    const tagBadge = tag ? `[${tag.toUpperCase()}]` : '';

    entry.innerHTML = `
      <span class="log-time">${timeStr}</span>
      <span class="log-tag">${tagBadge}</span>
      <span class="log-level ${levelClass}">${statusBadge}</span>
      <span class="log-msg">${escapeHtml(String(message))}</span>
    `;

    terminal.appendChild(entry);
    terminal.scrollTop = terminal.scrollHeight;
  };

  // Helper alias for internal calls
  const log = window.logToTerminal;

  // =========================================================================
  // 1. THREE.JS 3D TELEMETRY CORE (WEBGL 60FPS)
  // =========================================================================
  let scene, camera, renderer;
  let innerCoreMesh, wireframeMesh, gimbalRing1, gimbalRing2, pointLight;
  let targetRotationSpeed = 0.005;
  let currentRotationSpeed = 0.005;
  let clock = new THREE.Clock();

  function initThreeScene() {
    if (!THREE || !DOM.canvas || !DOM.canvasContainer) return;

    const width = DOM.canvasContainer.clientWidth || 300;
    const height = DOM.canvasContainer.clientHeight || 200;

    scene = new THREE.Scene();
    camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 100);
    camera.position.set(0, 0, 5.5);

    try {
      renderer = new THREE.WebGLRenderer({
        canvas: DOM.canvas,
        antialias: true,
        alpha: true,
        powerPreference: 'high-performance'
      });
      renderer.setSize(width, height);
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));

      // --- Geodesic Inner Core ---
      const coreGeometry = new THREE.IcosahedronGeometry(1.2, 1);
      const coreMaterial = new THREE.MeshStandardMaterial({
        color: 0x1A1E26,
        roughness: 0.35,
        metalness: 0.85,
        flatShading: true
      });
      innerCoreMesh = new THREE.Mesh(coreGeometry, coreMaterial);
      scene.add(innerCoreMesh);

      // --- Wireframe Shell ---
      const wireframeGeometry = new THREE.IcosahedronGeometry(1.28, 1);
      const wireframeEdges = new THREE.EdgesGeometry(wireframeGeometry);
      const wireframeMat = new THREE.LineBasicMaterial({
        color: 0x475569,
        linewidth: 1.2,
        transparent: true,
        opacity: 0.65
      });
      wireframeMesh = new THREE.LineSegments(wireframeEdges, wireframeMat);
      scene.add(wireframeMesh);

      // --- Orbital Gimbal Rings ---
      const ring1Geom = new THREE.TorusGeometry(1.9, 0.022, 16, 90);
      const ring1Mat = new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.9, roughness: 0.2 });
      gimbalRing1 = new THREE.Mesh(ring1Geom, ring1Mat);
      gimbalRing1.rotation.x = Math.PI / 4;
      scene.add(gimbalRing1);

      const ring2Geom = new THREE.TorusGeometry(2.18, 0.022, 16, 90);
      const ring2Mat = new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.9, roughness: 0.2 });
      gimbalRing2 = new THREE.Mesh(ring2Geom, ring2Mat);
      gimbalRing2.rotation.y = Math.PI / 3;
      scene.add(gimbalRing2);

      // --- Lights ---
      const ambientLight = new THREE.AmbientLight(0x0F1318, 1.2);
      scene.add(ambientLight);

      pointLight = new THREE.PointLight(0xFF6B2B, 1.5, 12);
      pointLight.position.set(2, 3, 3);
      scene.add(pointLight);

      const rimLight = new THREE.DirectionalLight(0xE2E8F0, 0.9);
      rimLight.position.set(-3, -2, -2);
      scene.add(rimLight);

      window.addEventListener('resize', onWindowResize);
      animate();
    } catch (e) {
      console.warn('Three.js initialization skipped or fallback:', e);
    }
  }

  function onWindowResize() {
    if (!renderer || !camera || !DOM.canvasContainer) return;
    const w = DOM.canvasContainer.clientWidth;
    const h = DOM.canvasContainer.clientHeight;
    if (w && h) {
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    }
  }

  function setCoreState(mode) {
    State.coreMode = mode;
    if (DOM.coreStateBadge) {
      DOM.coreStateBadge.textContent = `STATE: ${mode}`;
    }

    if (!pointLight || !wireframeMesh) return;

    switch (mode) {
      case 'IDLE':
        targetRotationSpeed = 0.005;
        pointLight.color.setHex(0x64748B);
        wireframeMesh.material.color.setHex(0x475569);
        camera.fov = 45;
        camera.updateProjectionMatrix();
        break;

      case 'SCANNING':
        targetRotationSpeed = 0.018;
        pointLight.color.setHex(0xFF6B2B);
        wireframeMesh.material.color.setHex(0xFF6B2B);
        camera.fov = 45;
        camera.updateProjectionMatrix();
        break;

      case 'VIDEO':
        targetRotationSpeed = 0.045;
        pointLight.color.setHex(0xFF8E4D);
        wireframeMesh.material.color.setHex(0xF97316);
        camera.fov = 43;
        camera.updateProjectionMatrix();
        break;

      case 'DOCUMENT':
        targetRotationSpeed = 0.012;
        pointLight.color.setHex(0x38BDF8);
        wireframeMesh.material.color.setHex(0x38BDF8);
        camera.fov = 45;
        camera.updateProjectionMatrix();
        break;

      case 'QUIZ':
        targetRotationSpeed = 0.022;
        pointLight.color.setHex(0xA855F7);
        wireframeMesh.material.color.setHex(0xC084FC);
        camera.fov = 45;
        camera.updateProjectionMatrix();
        break;

      case 'COMPLETED':
        targetRotationSpeed = 0.006;
        pointLight.color.setHex(0x10B981);
        wireframeMesh.material.color.setHex(0x10B981);
        camera.fov = 45;
        camera.updateProjectionMatrix();
        break;

      case 'PAUSED':
        targetRotationSpeed = 0.001;
        pointLight.color.setHex(0xF59E0B);
        wireframeMesh.material.color.setHex(0xF59E0B);
        break;
    }
  }

  function animate() {
    requestAnimationFrame(animate);

    const delta = clock.getDelta();
    const elapsedTime = clock.getElapsedTime();

    currentRotationSpeed += (targetRotationSpeed - currentRotationSpeed) * 0.08;

    if (innerCoreMesh && wireframeMesh) {
      innerCoreMesh.rotation.y += currentRotationSpeed;
      innerCoreMesh.rotation.x += currentRotationSpeed * 0.4;
      wireframeMesh.rotation.y += currentRotationSpeed;
      wireframeMesh.rotation.x += currentRotationSpeed * 0.4;

      if (State.coreMode === 'DOCUMENT') {
        const waveScale = 1.0 + Math.sin(elapsedTime * 3) * 0.04;
        innerCoreMesh.scale.set(waveScale, waveScale, waveScale);
      } else {
        innerCoreMesh.scale.set(1.0, 1.0, 1.0);
      }
    }

    if (gimbalRing1 && gimbalRing2) {
      gimbalRing1.rotation.z += currentRotationSpeed * 0.8;
      gimbalRing1.rotation.x += currentRotationSpeed * 0.5;
      gimbalRing2.rotation.y -= currentRotationSpeed * 0.9;
      gimbalRing2.rotation.z += currentRotationSpeed * 0.3;
    }

    if (renderer && scene && camera) {
      renderer.render(scene, camera);
    }
  }

  // =========================================================================
  // FIX 1: CLICK-SAFE SPATIAL 3D TILT (FREEZE TILT OVER CONTROLS)
  // =========================================================================
  function initSpatialTilt() {
    const cards = document.querySelectorAll('[data-tilt]');

    cards.forEach(card => {
      const specularOverlay = card.querySelector('.card-specular-overlay');

      card.addEventListener('mousemove', e => {
        // CRITICAL FIX 1: If cursor is hovering over any button or input, FREEZE TILT!
        if (e.target.closest('button, input, select, textarea, .tactile-btn, .terminal-btn, .recessed-input-slot')) {
          return;
        }

        const rect = card.getBoundingClientRect();
        const x = e.clientX - rect.left;
        const y = e.clientY - rect.top;

        const normX = (x / rect.width) * 2 - 1;
        const normY = (y / rect.height) * 2 - 1;

        const tiltX = -normY * 3.5;
        const tiltY = normX * 3.5;

        card.style.transform = `perspective(1200px) rotateX(${tiltX.toFixed(2)}deg) rotateY(${tiltY.toFixed(2)}deg)`;

        if (specularOverlay) {
          specularOverlay.style.background = `radial-gradient(circle at ${x}px ${y}px, rgba(255, 255, 255, 0.08) 0%, transparent 65%)`;
        }
      });

      card.addEventListener('mouseleave', () => {
        card.style.transform = 'perspective(1200px) rotateX(0deg) rotateY(0deg)';
      });
    });
  }

  // =========================================================================
  // GLOBAL UI UPDATE HELPERS (ACCESSIBLE TO PYTHON EVALUATE_JS)
  // =========================================================================
  window.updateStatus = function (status) {
    if (!status) return;
    State.systemStatus = status;

    if (DOM.systemStatusText) {
      DOM.systemStatusText.textContent = status.toUpperCase();
    }
    if (DOM.hudBadge) {
      DOM.hudBadge.textContent = status.toUpperCase();
    }

    const s = status.toLowerCase();
    if (s.includes('hoàn thành') || s.includes('complete') || s.includes('xong')) {
      DOM.systemLed.className = 'status-indicator-dot completed';
      DOM.hudBadge.className = 'active-badge completed';
      setCoreState('COMPLETED');
    } else if (s.includes('tạm dừng') || s.includes('pause')) {
      DOM.systemLed.className = 'status-indicator-dot';
      DOM.hudBadge.className = 'active-badge';
      setCoreState('PAUSED');
    } else if (s.includes('video')) {
      DOM.systemLed.className = 'status-indicator-dot active';
      DOM.hudBadge.className = 'active-badge running';
      setCoreState('VIDEO');
    } else if (s.includes('tài liệu') || s.includes('đọc')) {
      DOM.systemLed.className = 'status-indicator-dot active';
      DOM.hudBadge.className = 'active-badge running';
      setCoreState('DOCUMENT');
    } else if (s.includes('trắc nghiệm') || s.includes('quiz')) {
      DOM.systemLed.className = 'status-indicator-dot active';
      DOM.hudBadge.className = 'active-badge running';
      setCoreState('QUIZ');
    } else if (s.includes('quét') || s.includes('lộ trình') || s.includes('kiểm tra')) {
      DOM.systemLed.className = 'status-indicator-dot active';
      DOM.hudBadge.className = 'active-badge running';
      setCoreState('SCANNING');
    } else if (s.includes('sẵn sàng') || s.includes('ready')) {
      DOM.systemLed.className = 'status-indicator-dot';
      DOM.hudBadge.className = 'active-badge';
      setCoreState('IDLE');
    }
  };

  window.updateProgress = function (data) {
    if (!data) return;
    if (typeof data === 'string') {
      try { data = JSON.parse(data); } catch (e) { return; }
    }

    if (data.learning_path_pct !== undefined) {
      State.lpProgress = data.learning_path_pct;
      const pctStr = `${data.learning_path_pct.toFixed(1)}%`;
      if (DOM.lpProgressPct) DOM.lpProgressPct.textContent = pctStr;
      if (DOM.lpProgressBar) DOM.lpProgressBar.style.width = pctStr;
      if (data.learning_path_pct >= 99.9) {
        if (DOM.lpProgressBar) DOM.lpProgressBar.classList.add('completed');
        setCoreState('COMPLETED');
      }
    }

    if (data.courses_done !== undefined && DOM.statCourses) {
      State.coursesDone = data.courses_done;
      DOM.statCourses.textContent = String(data.courses_done);
    }

    if (data.lectures_done !== undefined && DOM.statLectures) {
      State.lecturesDone = data.lectures_done;
      DOM.statLectures.textContent = String(data.lectures_done);
    }

    if (data.course_title && DOM.hudCourse) {
      DOM.hudCourse.textContent = data.course_title;
    }
    if (data.section_title && DOM.hudSection) {
      DOM.hudSection.textContent = data.section_title;
    }
    if (data.lecture_title && DOM.hudLecture) {
      DOM.hudLecture.textContent = data.lecture_title;
    }
  };

  window.setEngineState = function (running, paused) {
    State.isRunning = !!running;
    State.isPaused = !!paused;

    if (DOM.statEngineState) {
      DOM.statEngineState.textContent = running ? (paused ? 'PAUSED' : 'ACTIVE') : 'STANDBY';
    }

    if (DOM.btnStart) DOM.btnStart.disabled = running && !paused;
    if (DOM.btnPause) DOM.btnPause.disabled = !running;
    if (DOM.btnStop) DOM.btnStop.disabled = !running;

    if (DOM.textPause && DOM.btnPause) {
      if (paused) {
        DOM.textPause.textContent = 'RESUME ENGINE';
        DOM.btnPause.classList.add('resumed');
      } else {
        DOM.textPause.textContent = 'PAUSE ENGINE';
        DOM.btnPause.classList.remove('resumed');
      }
    }
  };

  window.onBrowserOnline = function () {
    window.logToTerminal('BROWSER', 'ONLINE', 'Persistent session opened. Please log in and navigate to your Learning Path.');
    window.updateStatus('Trình duyệt sẵn sàng');
    setCoreState('IDLE');
    if (DOM.btnStart) DOM.btnStart.disabled = false;
  };

  window.onHalted = function () {
    window.logToTerminal('PIPELINE', 'WARN', 'Automation pipeline halted by operator.');
    window.setEngineState(false, false);
    window.updateStatus('Đã dừng');
    setCoreState('IDLE');
  };

  window.onPauseToggled = function (isPaused) {
    window.setEngineState(true, isPaused);
    setCoreState(isPaused ? 'PAUSED' : 'VIDEO');
  };

  // =========================================================================
  // FIX 2 & FIX 3: EXPLICIT EVENT BINDINGS WITH USER ACK & TRY/CATCH REPORTING
  // =========================================================================
  function bindActionListeners() {
    // 1. LAUNCH B-BROWSER
    if (DOM.btnOpenBrowser) {
      DOM.btnOpenBrowser.addEventListener('click', async (e) => {
        e.preventDefault();
        const url = (DOM.lpUrlInput ? DOM.lpUrlInput.value.trim() : '') || 'https://fpl.udemy.com/';
        window.logToTerminal('USER', 'ACTION', `Triggering Launch Browser for: ${url}`);

        try {
          if (window.pywebview && window.pywebview.api && window.pywebview.api.launch_browser) {
            const res = await window.pywebview.api.launch_browser(url);
            window.logToTerminal('BRIDGE', 'SUCCESS', `Launch Browser dispatched: ${JSON.stringify(res)}`);
          } else {
            window.logToTerminal('BRIDGE', 'WARN', 'pywebview API not available. Running mock launch.');
            window.onBrowserOnline();
          }
        } catch (err) {
          window.logToTerminal('BRIDGE', 'ERROR', `Launch Browser failed: ${err.message || err}`);
        }
      });
    }

    // 2. EXECUTE PIPELINE
    if (DOM.btnStart) {
      DOM.btnStart.addEventListener('click', async (e) => {
        e.preventDefault();
        const url = (DOM.lpUrlInput ? DOM.lpUrlInput.value.trim() : '') || 'https://fpl.udemy.com/';
        window.logToTerminal('USER', 'ACTION', `Triggering Execute Pipeline for: ${url}`);
        window.setEngineState(true, false);
        setCoreState('SCANNING');

        try {
          if (window.pywebview && window.pywebview.api && window.pywebview.api.start_pipeline) {
            const res = await window.pywebview.api.start_pipeline(url);
            window.logToTerminal('BRIDGE', 'SUCCESS', `Pipeline execution started: ${JSON.stringify(res)}`);
          } else {
            window.logToTerminal('BRIDGE', 'WARN', 'pywebview API not available. Running mock pipeline.');
          }
        } catch (err) {
          window.logToTerminal('BRIDGE', 'ERROR', `Start Pipeline failed: ${err.message || err}`);
          window.setEngineState(false, false);
          setCoreState('IDLE');
        }
      });
    }

    // 3. PAUSE ENGINE
    if (DOM.btnPause) {
      DOM.btnPause.addEventListener('click', async (e) => {
        e.preventDefault();
        window.logToTerminal('USER', 'ACTION', 'Triggering Pause / Resume Engine...');

        try {
          if (window.pywebview && window.pywebview.api && window.pywebview.api.pause_pipeline) {
            const res = await window.pywebview.api.pause_pipeline();
            window.logToTerminal('BRIDGE', 'SUCCESS', `Pause state changed: ${JSON.stringify(res)}`);
            if (res && res.paused !== undefined) {
              window.onPauseToggled(res.paused);
            }
          } else {
            const nextPaused = !State.isPaused;
            window.onPauseToggled(nextPaused);
          }
        } catch (err) {
          window.logToTerminal('BRIDGE', 'ERROR', `Pause toggle failed: ${err.message || err}`);
        }
      });
    }

    // 4. HALT EXECUTION
    if (DOM.btnStop) {
      DOM.btnStop.addEventListener('click', async (e) => {
        e.preventDefault();
        window.logToTerminal('USER', 'ACTION', 'Triggering Halt Execution...');

        try {
          if (window.pywebview && window.pywebview.api && window.pywebview.api.halt_pipeline) {
            const res = await window.pywebview.api.halt_pipeline();
            window.logToTerminal('BRIDGE', 'WARN', `Halt Execution confirmed: ${JSON.stringify(res)}`);
          }
          window.onHalted();
        } catch (err) {
          window.logToTerminal('BRIDGE', 'ERROR', `Halt Execution failed: ${err.message || err}`);
        }
      });
    }

    // 5. PASTE CLIPBOARD
    if (DOM.btnPaste) {
      DOM.btnPaste.addEventListener('click', async (e) => {
        e.preventDefault();
        window.logToTerminal('USER', 'ACTION', 'Reading clipboard URL...');
        let text = '';

        try {
          if (navigator.clipboard && navigator.clipboard.readText) {
            text = await navigator.clipboard.readText();
          }
        } catch (e) {
          // Fallback to python backend clipboard
        }

        if (!text) {
          try {
            if (window.pywebview && window.pywebview.api && window.pywebview.api.get_clipboard) {
              const res = await window.pywebview.api.get_clipboard();
              if (res && res.text) text = res.text;
            }
          } catch (e) {
            window.logToTerminal('BRIDGE', 'ERROR', `Clipboard bridge failed: ${e.message || e}`);
          }
        }

        if (text && text.trim()) {
          DOM.lpUrlInput.value = text.trim();
          window.logToTerminal('USER', 'SUCCESS', `Pasted URL: ${text.trim()}`);
        } else {
          window.logToTerminal('USER', 'WARN', 'Clipboard is empty or access denied.');
        }
      });
    }

    // 6. CLEAR TERMINAL LOG
    if (DOM.btnClearLog) {
      DOM.btnClearLog.addEventListener('click', (e) => {
        e.preventDefault();
        if (DOM.terminalView) {
          DOM.terminalView.innerHTML = '';
        }
        window.logToTerminal('CONSOLE', 'CLEAR', 'Terminal buffer cleared.');
      });
    }

    // 7. COPY TERMINAL LOG
    if (DOM.btnCopyLog) {
      DOM.btnCopyLog.addEventListener('click', async (e) => {
        e.preventDefault();
        const text = DOM.terminalView ? DOM.terminalView.innerText : '';
        try {
          if (navigator.clipboard && navigator.clipboard.writeText) {
            await navigator.clipboard.writeText(text);
          }
          const span = DOM.btnCopyLog.querySelector('span');
          if (span) {
            const oldText = span.textContent;
            span.textContent = 'COPIED!';
            setTimeout(() => { span.textContent = oldText; }, 1500);
          }
          window.logToTerminal('CONSOLE', 'INFO', 'Terminal logs copied to clipboard.');
        } catch (err) {
          window.logToTerminal('CONSOLE', 'ERROR', `Failed to copy logs: ${err.message || err}`);
        }
      });
    }
  }

  // =========================================================================
  // FIX 3: PYWEBVIEW HANDSHAKE (PYWEBVIEWREADY + POLLING FALLBACK)
  // =========================================================================
  async function performHandshake() {
    if (State.bridgeReady) return;
    if (window.pywebview && window.pywebview.api && window.pywebview.api.ping) {
      State.bridgeReady = true;
      window.logToTerminal('BRIDGE', 'INFO', 'pywebview API detected. Handshaking with Python...');
      try {
        const pong = await window.pywebview.api.ping();
        window.logToTerminal('BRIDGE', 'ONLINE', `Handshake confirmed: ${JSON.stringify(pong)}`);
        window.updateStatus('Trình duyệt sẵn sàng');
      } catch (err) {
        window.logToTerminal('BRIDGE', 'ERROR', `Ping handshake failed: ${err.message || err}`);
      }
    }
  }

  function initBridgeWatcher() {
    window.addEventListener('pywebviewready', () => {
      performHandshake();
    });

    let pollCount = 0;
    const pollInterval = setInterval(() => {
      pollCount++;
      if (State.bridgeReady || pollCount > 50) {
        clearInterval(pollInterval);
        if (!State.bridgeReady) {
          window.logToTerminal('BRIDGE', 'WARN', 'Standalone preview mode: pywebview bridge not detected.');
          window.updateStatus('Sẵn sàng');
        }
      } else {
        performHandshake();
      }
    }, 100);
  }

  // =========================================================================
  // BOOTSTRAP INITIALIZATION
  // =========================================================================
  document.addEventListener('DOMContentLoaded', () => {
    cacheDOM();
    window.logToTerminal('SYSTEM', 'BOOT', 'Spatial Telemetry & Execution Suite v3.2 initialized.');
    initThreeScene();
    initSpatialTilt();
    bindActionListeners();
    initBridgeWatcher();
  });

})();
