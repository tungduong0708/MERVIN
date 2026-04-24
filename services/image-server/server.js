// server.js
import express from "express";
import path from "path";
import { fileURLToPath } from "url";

const app = express();

// Fix __dirname for ES modules
const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

// Serve all files inside ./images directory
app.use("/images", express.static(path.join(__dirname, "images")));

// Example endpoint: list available images
import fs from "fs";
app.get("/list", (req, res) => {
  const files = fs.readdirSync(path.join(__dirname, "images"));
  res.json(files);
});

const PORT = 8000;
app.listen(PORT, "0.0.0.0", () => {
  console.log(`✅ Image server running at http://localhost:${PORT}`);
  console.log(`🔗 Access images via http://localhost:${PORT}/images/<filename>`);
});
