import { ref } from 'vue';
// The dashboard keeps cached measurement/config compatibility. KM003C commands
// belong exclusively to the shared PD workbench, never to a second controller.
export function createDashboardProtocols() {
  return {
    pdMeas: ref({ v: null, i: null }), pdProtocol: ref('pd'),
    qc3Voltage: ref(5000), ufcsPos: ref(1), ufcsVolt: ref(5000),
    ufcsCur: ref(3000), ufcsPdoList: ref([])
  };
}
