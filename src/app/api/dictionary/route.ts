import { NextRequest, NextResponse } from "next/server";
import { getSessionFromRequest } from "@/lib/auth/session";
import { loadDictionaryForUser } from "@/lib/db/dictionary";

export async function GET(req: NextRequest) {
  try {
    const authSession = await getSessionFromRequest(req);
    const { glossaryMap, specialTerms } = await loadDictionaryForUser(authSession?.userId);
    return NextResponse.json({
      success: true,
      glossary: glossaryMap,
      specialTerms,
    });
  } catch (error: any) {
    console.error("GET /api/dictionary error:", error);
    return NextResponse.json({ success: false, error: error.message }, { status: 500 });
  }
}
