/** Export feedback belongs to its source drawing, not to the next opened file. */
export function drawingPresentation(state, result) {
  return { ...state, export: result && result.document === state.selected_id
    ? state.export : { state: 'idle', filename: '', error: '' } }
}
