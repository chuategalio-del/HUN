import { requireFounder } from "../../lib/require-founder";
import { FounderLogoutButton } from "./logout-button";

export const dynamic = "force-dynamic";

export default async function ClosedPage() {
  const founder = await requireFounder();

  return (
    <main style={{maxWidth:760,margin:"12vh auto",padding:24,fontFamily:"Arial",color:"#edf3ff"}}>
      <a href="/" style={{color:"#9be6d0"}}>← HUN</a>
      <p style={{letterSpacing:3,fontSize:11,color:"#ffbd8b",marginTop:60}}>HUN CLOSED · FOUNDER SPACE</p>
      <h1 style={{fontSize:48,letterSpacing:-2}}>Private control plane.</h1>
      <p style={{color:"#94a3b8",lineHeight:1.8}}>Founder session verified by the HUN Identity API.</p>
      <p style={{color:"#cbd5e1"}}>Signed in as: {founder.email}</p>
      <FounderLogoutButton />
      <section style={{marginTop:40,padding:18,border:"1px solid #334155",borderRadius:12}}>
        <strong>Foundation status</strong>
        <p style={{color:"#94a3b8",lineHeight:1.7,marginBottom:0}}>Identity protection is active for this route. Founder controls, private data, and AI operations are not enabled yet.</p>
      </section>
    </main>
  );
}
