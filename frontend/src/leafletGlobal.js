import * as Leaflet from "leaflet";

// Plain, mutable copy of Leaflet so plugins can attach to it
const L = { ...Leaflet };
window.L = L;

export default L;