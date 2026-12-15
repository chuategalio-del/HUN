const capabilities = [
  ["01", "Create", "Build websites, applications, tools, and digital experiences."],
  ["02", "Coordinate", "Organize specialist AI agents around real projects."],
  ["03", "Operate", "Test, monitor, improve, and ship with controlled permissions."],
];

export default function Home() {
  return (
    <main className="shell">
      <nav className="nav">
        <a className="brand" href="/">HUN<span>·</span></a>
        <span className="nav-label">HYPOTHETICAL UNIVERSE NETWORK</span>
        <a className="nav-link" href="/closed">Founder access ↗</a>
      </nav>

      <section className="hero">
        <div className="eyebrow"><span className="pulse" /> A universe built to create</div>
        <h1>Ideas become<br /><em>working worlds.</em></h1>
        <p className="intro">
          HUN is an AI-first environment for creating digital products,
          coordinating intelligent systems, and turning ambitious ideas into reality.
        </p>
        <div className="actions">
          <a className="primary" href="#capabilities">Explore HUN <span>↗</span></a>
          <a className="secondary" href="/open">Enter Open space</a>
        </div>
        <div className="orbit orbit-one" />
        <div className="orbit orbit-two" />
        <div className="core-glow" />
      </section>

      <section className="capabilities" id="capabilities">
        <div className="section-heading">
          <span>THE FOUNDATION</span>
          <h2>One network. Many possibilities.</h2>
        </div>
        <div className="cap-grid">
          {capabilities.map(([number, title, description]) => (
            <article className="cap-card" key={number}>
              <span className="cap-number">{number}</span>
              <h3>{title}</h3>
              <p>{description}</p>
            </article>
          ))}
        </div>
      </section>

      <footer><span>HUN FOUNDATION · 0.1.0</span><span>Built for possibility.</span></footer>
    </main>
  );
}
