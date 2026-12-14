import { ImageResponse } from "next/og";

export const alt = "JobSense: hybrid job search";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function OpengraphImage() {
  return new ImageResponse(
    <div
      style={{
        width: "100%",
        height: "100%",
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        padding: 96,
        background: "#0c0c0e",
        color: "#ededf0",
      }}
    >
      <div style={{ display: "flex", fontSize: 96, fontWeight: 700 }}>
        Job<span style={{ color: "#a5a1ff" }}>Sense</span>
      </div>
      <div style={{ fontSize: 40, color: "#a1a1aa", marginTop: 24 }}>
        Job search by keyword, by meaning, or both
      </div>
    </div>,
    size,
  );
}
