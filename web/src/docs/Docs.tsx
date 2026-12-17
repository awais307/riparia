import { useEffect } from "react";
import { NavLink, useParams } from "react-router-dom";
import { TopBar } from "../App";
import { SECTIONS } from "./content";

export default function Docs() {
  const { section } = useParams();
  const current = SECTIONS.find((s) => s.slug === section) ?? SECTIONS[0];
  useEffect(() => {
    document.title = `${current.title} · riparia`;
    window.scrollTo(0, 0);
    return () => { document.title = "riparia — treaty negotiation game"; };
  }, [current]);
  return (
    <>
      <TopBar />
      <main className="docs">
        <aside aria-label="Documentation">
          {SECTIONS.map((s) => (
            <NavLink key={s.slug} to={`/docs/${s.slug}`} className={s === current ? "active" : ""}>{s.title}</NavLink>
          ))}
        </aside>
        <article>
          <h1>{current.heading}</h1>
          <current.Body />
        </article>
      </main>
    </>
  );
}
