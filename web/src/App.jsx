import React, { useEffect, useState } from "react";
import Landing from "./screens/Landing.jsx";
import Analyzer from "./screens/Analyzer.jsx";
import Compare from "./screens/Compare.jsx";
import About from "./screens/About.jsx";
import { getSamples } from "./api.js";

export default function App() {
  const [page, setPage] = useState("home");
  const [dark, setDark] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const [wide, setWide] = useState(true);
  const [samples, setSamples] = useState([]);

  // theme
  useEffect(() => {
    let saved = null;
    try { saved = localStorage.getItem("satquery-theme-light"); } catch {}
    if (saved === "dark") setDark(true);
  }, []);
  useEffect(() => {
    document.documentElement.setAttribute("data-theme", dark ? "dark" : "light");
    try { localStorage.setItem("satquery-theme-light", dark ? "dark" : "light"); } catch {}
  }, [dark]);

  // scroll + responsive
  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    const mq = window.matchMedia("(min-width: 900px)");
    const onMq = () => setWide(mq.matches);
    onMq();
    mq.addEventListener("change", onMq);
    return () => { window.removeEventListener("scroll", onScroll); mq.removeEventListener("change", onMq); };
  }, []);

  // samples (shared across screens)
  useEffect(() => { getSamples().then(setSamples).catch(() => setSamples([])); }, []);

  const go = (p) => { setPage(p); window.scrollTo(0, 0); };
  const nav = { go, page };

  const transparentNav = page === "home" && !scrolled;

  return (
    <div style={{ background: "var(--bg)", color: "var(--ink)", minHeight: "100vh", overflowX: "hidden" }}>
      <Nav
        go={go} page={page} wide={wide}
        navBg={transparentNav ? "transparent" : "rgba(var(--bg-rgb),0.72)"}
        navLine={transparentNav ? "transparent" : "rgba(var(--ink-rgb),0.07)"}
        navBlur={transparentNav ? "none" : "blur(20px)"}
        dark={dark} toggleTheme={() => setDark((v) => !v)}
      />

      {page === "home" && <Landing nav={nav} samples={samples} />}
      {page === "analyzer" && <Analyzer samples={samples} />}
      {page === "compare" && <Compare samples={samples} />}
      {page === "about" && <About />}

      <Footer go={go} />
    </div>
  );
}

function Nav({ go, wide, navBg, navBlur, navLine, dark, toggleTheme }) {
  const link = {
    border: "none", background: "none", cursor: "pointer", fontFamily: "inherit",
    fontSize: 14, color: "var(--ink-2)", padding: "8px 18px", borderRadius: 999,
  };
  return (
    <nav style={{
      position: "fixed", top: 0, left: 0, right: 0, zIndex: 100, display: "flex",
      alignItems: "center", justifyContent: "space-between", gap: 16,
      padding: "14px clamp(16px,4vw,40px)", background: navBg,
      backdropFilter: navBlur, WebkitBackdropFilter: navBlur,
      borderBottom: `1px solid ${navLine}`, transition: "background .25s ease, border-color .25s ease",
    }}>
      <button onClick={() => go("home")} style={{ display: "flex", alignItems: "center", gap: 10, background: "none", border: "none", padding: 0, cursor: "pointer", color: "var(--ink)" }}>
        <span style={{ width: 22, height: 22, borderRadius: "50%", border: "1.5px solid var(--ink)", display: "block", position: "relative" }}>
          <span style={{ position: "absolute", inset: 6, borderRadius: "50%", background: "var(--accent)", display: "block" }} />
        </span>
        <span style={{ fontSize: 17, fontWeight: 600, letterSpacing: "-0.02em" }}>SatQuery AI</span>
      </button>

      {wide && (
        <div style={{ display: "flex", gap: 4, padding: 6, borderRadius: 999, background: "rgba(var(--surface-rgb),0.62)", backdropFilter: "blur(16px)", WebkitBackdropFilter: "blur(16px)", boxShadow: "0 1px 0 rgba(var(--surface-rgb),0.9) inset, 0 6px 24px rgba(var(--ink-rgb),0.06)" }}>
          <button className="sq-navbtn" style={link} onClick={() => go("home")}>Platform</button>
          <button className="sq-navbtn" style={link} onClick={() => go("analyzer")}>Analyzer</button>
          <button className="sq-navbtn" style={link} onClick={() => go("compare")}>Compare</button>
          <button className="sq-navbtn" style={link} onClick={() => go("about")}>About</button>
        </div>
      )}

      <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
        <button onClick={toggleTheme} aria-label="Toggle dark mode" className="sq-ghost" style={{ width: 38, height: 38, display: "flex", alignItems: "center", justifyContent: "center", border: "1px solid rgba(var(--ink-rgb),0.16)", background: "rgba(var(--surface-rgb),0.6)", borderRadius: 999, cursor: "pointer", fontFamily: "'IBM Plex Mono',monospace", fontSize: 13, color: "var(--ink)" }}>{dark ? "☀" : "☾"}</button>
        <button onClick={() => go("about")} className="sq-ghost" style={{ border: "1px solid rgba(var(--ink-rgb),0.16)", background: "rgba(var(--surface-rgb),0.6)", cursor: "pointer", fontSize: 14, color: "var(--ink)", padding: "9px 20px", borderRadius: 999 }}>Docs</button>
        <button onClick={() => go("analyzer")} className="sq-solid" style={{ border: "none", background: "var(--btn-bg)", cursor: "pointer", fontSize: 14, color: "var(--btn-fg)", padding: "10px 22px", borderRadius: 999 }}>Try it free</button>
      </div>
    </nav>
  );
}

function Footer({ go }) {
  const link = { border: "none", background: "none", padding: 0, cursor: "pointer", fontFamily: "inherit", fontSize: 14, color: "var(--muted)" };
  return (
    <footer style={{ borderTop: "1px solid rgba(var(--ink-rgb),0.1)", padding: "40px clamp(16px,4vw,40px)" }}>
      <div style={{ maxWidth: 1180, margin: "0 auto", display: "flex", flexWrap: "wrap", gap: 16, alignItems: "center", justifyContent: "space-between" }}>
        <span style={{ fontSize: 14, color: "var(--muted-2)" }}>SatQuery AI · Team TechTonics · SIH 2026</span>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 24 }}>
          <button className="sq-footlink" style={link} onClick={() => go("home")}>Platform</button>
          <button className="sq-footlink" style={link} onClick={() => go("analyzer")}>Analyzer</button>
          <button className="sq-footlink" style={link} onClick={() => go("compare")}>Compare</button>
          <button className="sq-footlink" style={link} onClick={() => go("about")}>About</button>
        </div>
      </div>
    </footer>
  );
}
