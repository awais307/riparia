import { Link, Route, Routes } from "react-router-dom";
import Docs from "./docs/Docs";
import Join from "./screens/Join";
import Play from "./screens/Play";
import Facilitator from "./screens/Facilitator";

export function TopBar({ right }: { right?: React.ReactNode }) {
  return (
    <header className="top">
      <Link to="/" className="brand">ripari<span>a</span></Link>
      <span className="sub" style={{ fontSize: 12 }}>treaty negotiation game</span>
      <nav>
        <Link to="/docs/play" target={right ? "_blank" : undefined}>How to play</Link>
        <Link to="/docs" target={right ? "_blank" : undefined}>Docs</Link>
      </nav>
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
      <Route path="/docs/:section?" element={<Docs />} />
      <Route path="*" element={<Join />} />
    </Routes>
  );
}
