/** Connection feedback stays in the device indicator and the inline error. */
export function createPdConnection(context) {
  async function connectPd() {
    const result = await context.pdPost('/api/pd/connect', {});
    if (result.ignored) return;
    if (result.ok) context.deviceStore?.updateStatus('KM003C', true, result.info || '');
  }
  async function disconnectPd() {
    if (context.controlsDisabled.value) return;
    context.cancelSlider();
    const result = await context.pdPost('/api/pd/disconnect', {});
    if (result.ignored) return;
    if (result.ok) {
      context.deviceStore?.updateStatus('KM003C', false);
      context.pdos.value = [];
      context.selectedPPSPos.value = '';
      context.updateOutput(null, null);
    }
  }
  return { connectPd, disconnectPd };
}
