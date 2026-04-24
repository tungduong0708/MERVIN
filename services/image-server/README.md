Got it 🚀 — let’s make a **full server** you can run locally, then expose with ngrok. Since you just need to serve images, we’ll use **Node.js + Express**, which is lightweight and reliable.

---

## 🔹 Full Server Code (`server.js`)

```js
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
```

---

## 🔹 Project Structure

```
my-server/
 ├── server.js
 └── images/
      ├── photo1.jpg
      ├── photo2.png
      └── photo3.jpeg
```

---

## 🔹 Install & Run

1. Initialize project:

   ```bash
   mkdir my-server && cd my-server
   npm init -y
   npm install express
   ```
2. Save the code above as `server.js`.
3. Make an `images/` folder and put your images inside.
4. Run the server:

   ```bash
   node server.js
   ```

---

## 🔹 Test Locally

* Open in browser:

  * `http://localhost:8000/images/photo1.jpg`
  * `http://localhost:8000/list` → shows JSON of available images.

---

## 🔹 Expose with ngrok

In another terminal:

```bash
ngrok http 8000
```

You’ll get a URL like:

```
https://abc123.ngrok-free.app
```

Now you can share:

* `https://abc123.ngrok-free.app/images/photo1.jpg`
* `https://abc123.ngrok-free.app/list`

---

✅ This way, your 5 users can either directly use image links or request `/list` to dynamically load available images into your frontend.

---

Do you want me to also show you a **frontend snippet** that fetches `/list` and renders all the images automatically in a grid?
