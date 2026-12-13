import { Route, Routes } from "react-router-dom";
import Join from "./screens/Join";
import Play from "./screens/Play";
import Facilitator from "./screens/Facilitator";

export function TopBar({ right }: { right?: React.ReactNode }) {
  return (
    <header className="top">
      <div className="brand">ripari<span>a</span></div>
      <span className="sub" style={{ fontSize: 12 }}>treaty negotiation game</span>
      <div className="who">{right}</div>
    </header>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Join />} />
      <Route path="/r/:code/play" element={<Play />} />
      <Route path="/r/:code/facilitator" element={<Facilitator />} />
      <Route path="*" element={<Join />} />
    </Routes>
  );
}
