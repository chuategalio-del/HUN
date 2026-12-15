"use client";

import { useState } from "react";
import type { FormEvent } from "react";

export default function FounderLoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      const response = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      if (!response.ok) {
        const result = await response.json().catch(() => ({}));
        setError(result.detail ?? "Unable to sign in.");
        return;
      }
      window.location.assign("/closed");
    } catch {
      setError("HUN Identity service is unavailable.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main style={{maxWidth:420,margin:"12vh auto",padding:24,fontFamily:"Arial",color:"#edf3ff"}}>
      <a href="/" style={{color:"#9be6d0"}}>← HUN</a>
      <p style={{letterSpacing:3,fontSize:11,color:"#ffbd8b",marginTop:60}}>HUN CLOSED · FOUNDER ACCESS</p>
      <h1 style={{fontSize:38,letterSpacing:-1}}>Founder sign in</h1>
      <form onSubmit={submit} style={{display:"grid",gap:14,marginTop:28}}>
        <label style={{display:"grid",gap:7,color:"#cbd5e1",fontSize:14}}>
          Email
          <input required type="email" autoComplete="username" value={email} onChange={e=>setEmail(e.target.value)} style={{padding:13,borderRadius:8,border:"1px solid #334155",background:"#0f172a",color:"#fff"}} />
        </label>
        <label style={{display:"grid",gap:7,color:"#cbd5e1",fontSize:14}}>
          Password
          <input required type="password" autoComplete="current-password" value={password} onChange={e=>setPassword(e.target.value)} style={{padding:13,borderRadius:8,border:"1px solid #334155",background:"#0f172a",color:"#fff"}} />
        </label>
        {error ? <p role="alert" style={{color:"#fca5a5",fontSize:13}}>{error}</p> : null}
        <button disabled={busy} type="submit" style={{padding:13,border:0,borderRadius:8,background:"#9be6d0",color:"#07111f",fontWeight:700,cursor:"pointer",opacity:busy?0.65:1}}>
          {busy ? "Verifying…" : "Sign in"}
        </button>
      </form>
    </main>
  );
}
