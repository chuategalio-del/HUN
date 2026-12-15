"use client";

export function FounderLogoutButton() {
  async function logout() {
    const response = await fetch("/api/auth/logout", { method: "POST" });
    if (response.ok) window.location.assign("/closed/login");
  }

  return (
    <button onClick={logout} style={{padding:"10px 14px",border:"1px solid #475569",borderRadius:8,background:"transparent",color:"#cbd5e1",cursor:"pointer"}}>
      Sign out
    </button>
  );
}
