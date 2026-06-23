/**
 * Injected into OHIF bootstrap (same origin as viewer). Listens for medimg.ohif.v1 parent messages.
 * Does not render DICOM SEG — forwards overlay to parent HUD and optional future OHIF extension hook.
 */
(function () {
  var CHANNEL = 'medimg.ohif.v1';
  var OVERLAY = 'medimg.viewer.overlay.v1';

  function parentOrigin() {
    try {
      if (document.referrer) return new URL(document.referrer).origin;
    } catch (e) {}
    return '*';
  }

  window.addEventListener('message', function (ev) {
    var data = ev.data;
    if (!data || typeof data.type !== 'string') return;
    if (data.type.indexOf(CHANNEL + '.') !== 0) return;

    if (data.type === CHANNEL + '.SET_OVERLAY' && data.overlay && data.overlay.schema === OVERLAY) {
      window.__medimgOverlay = data.overlay;
      try {
        window.dispatchEvent(new CustomEvent('medimg-overlay-updated', { detail: data.overlay }));
      } catch (e2) {}
    }

    if (data.type === CHANNEL + '.VIEWER_READY') {
      /* no-op */
    }
  });

  function notifyReady() {
    var msg = { type: CHANNEL + '.VIEWER_READY' };
    if (window.parent && window.parent !== window) {
      window.parent.postMessage(msg, parentOrigin());
    }
  }

  if (document.readyState === 'complete') notifyReady();
  else window.addEventListener('load', notifyReady);
})();