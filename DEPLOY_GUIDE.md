# FreshBooks Supermarket Billing & Accounting — Deployment Guide

## Option 1: Fastest (Cloudflare Pages Direct Upload — No Git Needed)
1. Unzip `supermarket-billing-webapp.zip`.
2. Go to [Cloudflare Dashboard](https://dash.cloudflare.com/) -> **Workers & Pages** -> **Create** -> **Pages** -> **Upload assets**.
3. Give your project a name (e.g., `my-supermarket-erp`).
4. Drag and drop the unzipped folder (containing `index.html`).
5. Click **Deploy site** — you will immediately get a live link like `https://my-supermarket-erp.pages.dev`.

## Option 2: GitHub + Cloudflare Pages (Recommended for Easy Updates)
1. Create a **new repository** on GitHub (e.g., `supermarket-billing-app`).
2. Upload `index.html` to the root of that repository and commit.
3. In Cloudflare Dashboard -> **Workers & Pages** -> **Create** -> **Pages** -> **Connect to Git**.
4. Select your new GitHub repository.
5. Set **Framework preset** to `None`, **Build command** empty, **Build output directory** `/` (or leave default).
6. Click **Save and Deploy**. Every time you update `index.html` in GitHub, Cloudflare Pages auto-updates your live app!

## How to Share with a Customer (Another Supermarket Owner)
1. Open your live site (`https://your-app.pages.dev`).
2. Sign in as **Super Admin** (default: `superadmin` / `admin123` — change this in **Admin Credentials** first!).
3. Click **Create Customer Login** and enter the customer's Name, Login ID, Password, and initial Business Name.
4. Click **Copy Share Link & Credentials** and send it to your customer on WhatsApp/Email.
5. When your customer opens that exact link on their device, their Login ID is automatically activated on their browser. Once they sign in, they can set up their own Supermarket Name, GSTIN, Address, add Staff logins, and start billing!

## Important Note on Data Storage & Cloud Sync
- This single-file web app stores data in each browser's local storage (zero server cost, works immediately on Cloudflare Pages).
- Use **Business Settings -> Download Backup (JSON)** regularly to back up data.
- If you later want real-time multi-device sync (e.g., 2 billing counters + owner's phone syncing live), connect a free cloud database like **Supabase** or **Firebase** to this frontend.
