import { useEffect, useMemo, useRef, useState } from "react";
import { MapContainer, TileLayer, Polyline, CircleMarker, Popup, useMap } from "react-leaflet";
import L from "leaflet";
import "./leafletGlobal.js";
import "leaflet.heat";

export const LEVELS = ["Low", "Moderate", "High", "Severe", "No Travel"];
export const COLORS = ["#22c55e", "#eab308", "#f97316", "#ef4444", "#7f1d1d"];
const WEIGHT = [0.12, 0.4, 0.62, 0.82, 1];
export const fmtT = (ts) => new Date(ts * 1000).toLocaleString([], { weekday: "short", hour: "2-digit", minute: "2-digit" });

function Heat({ heat, hour }) {
  const map = useMap(), layer = useRef();
  useEffect(() => {
    layer.current = L.heatLayer([], { radius: 32, blur: 28, max: 1, minOpacity: 0.25,
      gradient: { 0.15: "#22c55e", 0.4: "#eab308", 0.62: "#f97316", 0.82: "#ef4444", 1: "#7f1d1d" } }).addTo(map);
    return () => layer.current.remove();
  }, [map]);
  useEffect(() => { layer.current.setLatLngs(heat.points.map(([la, lo, lv]) => [la, lo, WEIGHT[lv[hour]]])); }, [heat, hour]);
  return null;
}

function Fit({ data }) {
  const map = useMap();
  useEffect(() => { map.fitBounds(data.routes.flatMap((r) => r.geometry), { padding: [30, 30] }); }, [data, map]);
  return null;
}

export default function MapView({ data, sel, onSelect }) {
  const [hour, setHour] = useState(0), [showHeat, setShowHeat] = useState(true);
  const route = data?.routes[sel];
  const slider = useMemo(() => data && (
    <div className="slider">
      <label><input type="checkbox" checked={showHeat} onChange={(e) => setShowHeat(e.target.checked)} /> Weather heatmap</label>
      <input type="range" min="0" max="48" value={hour} onChange={(e) => setHour(+e.target.value)} />
      <b>+{hour}h · {fmtT(data.heatmap.start + hour * 3600)}</b>
    </div>), [data, hour, showHeat]);
  return (
    <div className="mapwrap">
      <MapContainer center={[39, -98]} zoom={4} preferCanvas>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> &copy; <a href="https://carto.com/attributions">CARTO</a>'
          url="https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png"
          subdomains="abcd"
          maxZoom={19}
        />
        {data && <Fit data={data} />}
        {data && showHeat && <Heat heat={data.heatmap} hour={hour} />}
        {data?.routes.map((r) => r.index !== sel && (
          <Polyline key={r.index} positions={r.geometry} pathOptions={{ color: "#64748b", weight: 5, opacity: 0.7 }}
            eventHandlers={{ click: () => onSelect(r.index) }} />))}
        {route && <Polyline positions={route.geometry} pathOptions={{ color: "#1d4ed8", weight: 5 }} />}
        {route?.checkpoints.map((c) => (
          <CircleMarker key={c.mile} center={[c.lat, c.lon]} radius={7}
            pathOptions={{ color: "#fff", weight: 2, fillColor: COLORS[c.level], fillOpacity: 1 }}>
            <Popup><b>Mile {c.mile} · {LEVELS[c.level]}</b><br />ETA {fmtT(c.eta)}<br />
              Wind {c.wind.toFixed(0)} mph · Rain {c.rain.toFixed(2)} in/h · Snow {c.snow.toFixed(2)} in/h
              {c.drivers.load_rule && <><br />⚠ Raised by load rule</>}</Popup>
          </CircleMarker>))}
      </MapContainer>
      {slider}
    </div>);
}
