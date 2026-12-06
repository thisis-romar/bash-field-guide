(() => {
  const start = document.getElementById('start'),
    run = document.getElementById('run');
  const select = document.getElementById('examples'),
    status = document.getElementById('status');
  const termBox = document.getElementById('terminal');
  let vm,
    term,
    ready = false,
    serial = '';
  const pending = new URLSearchParams(location.search).get('example');
  const examples = fetch('examples.json')
    .then((r) => {
      if (!r.ok) throw Error(r.status);
      return r.json();
    })
    .then((rows) => {
      const groups = new Map();
      rows.forEach((row) => {
        if (!groups.has(row.group)) {
          const group = document.createElement('optgroup');
          group.label = row.group;
          groups.set(row.group, group);
          select.append(group);
        }
        groups.get(row.group).append(new Option(row.title, row.id));
      });
      if (rows.some((row) => row.id === pending)) select.value = pending;
    })
    .catch(() => {
      status.textContent = 'The example list could not be loaded.';
    });
  function resize() {
    if (!term) return;
    const cols = Math.max(
      28,
      Math.min(
        105,
        Math.floor((termBox.clientWidth - 28) / (term.options.fontSize * 0.61)),
      ),
    );
    term.resize(cols, 22);
    if (ready && vm)
      vm.serial_send_bytes(
        1,
        new TextEncoder().encode(term.rows + ' ' + cols + '\n'),
      );
  }
  start.onclick = async () => {
    start.disabled = true;
    status.textContent = 'Starting the Linux guest…';
    try {
      await examples;
      term = new Terminal({
        cols: 80,
        rows: 22,
        fontFamily: 'ui-monospace, Menlo, monospace',
        fontSize: innerWidth < 540 ? 13 : 16,
        convertEol: true,
        cursorBlink: true,
        screenReaderMode: true,
        theme: {
          background: '#102b26',
          foreground: '#edf6ec',
          cursor: '#e6b167',
        },
      });
      term.open(termBox);
      resize();
      async function asset(path) {
        const response = await fetch(path);
        if (!response.ok)
          throw Error(path + ' returned HTTP ' + response.status);
        return response.arrayBuffer();
      }
      const [module, bios, vga, kernel, root] = await Promise.all([
        asset('v86.wasm')
          .then((bytes) => WebAssembly.compile(bytes))
          .catch(async () =>
            WebAssembly.compile(await asset('v86-fallback.wasm')),
          ),
        asset('seabios.bin'),
        asset('vgabios.bin'),
        asset('vmlinuz-lts'),
        asset('root.cpio.gz'),
      ]);
      vm = new V86({
        wasm_fn: async (imports) =>
          (await WebAssembly.instantiate(module, imports)).exports,
        uart1: true,
        memory_size: 128 * 1024 * 1024,
        bios: { buffer: bios },
        vga_bios: { buffer: vga },
        bzimage: { buffer: kernel },
        initrd: { buffer: root },
        cmdline:
          'console=ttyS0,115200 rdinit=/guide-init loglevel=0 tsc=reliable random.trust_cpu=on',
        disable_speaker: true,
        disable_keyboard: true,
        autostart: true,
      });
      const decoder = new TextDecoder();
      let chunk = [],
        queued = false;
      function flush() {
        queued = false;
        if (!chunk.length) return;
        const data = decoder.decode(Uint8Array.from(chunk), { stream: true });
        chunk = [];
        serial += data;
        if (serial.length > 4000000) serial = serial.slice(-2000000);
        term.write(data);
        if (!ready && serial.includes('bash$ ')) {
          ready = true;
          resize();
          run.disabled = false;
          status.textContent = 'GNU Bash is ready in /work.';
          term.focus();
        }
      }
      vm.add_listener('serial0-output-byte', (byte) => {
        chunk.push(byte);
        if (!queued) {
          queued = true;
          setTimeout(flush, 0);
        }
      });
      term.onData((data) => vm.serial0_send(data));
      // The build verifier drives exactly this guest and reads the bytes also shown by xterm.
      window.bashLab = {
        read: () => serial,
        send: (data) => vm.serial0_send(data),
      };
      window.addEventListener('resize', resize);
    } catch (err) {
      term?.dispose();
      start.disabled = false;
      status.textContent =
        'Bash could not start. Check the connection and try again.';
      console.error(err);
    }
  };
  run.onclick = () => {
    if (!ready || !/^[a-z0-9-]+$/.test(select.value)) return;
    vm.serial0_send('practice ' + select.value + '\n');
    term.focus();
  };
})();
