import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import { AuthGate } from "@/components/auth/AuthGate";
import { Sidebar } from "@/components/layout/Sidebar";
import { Topbar } from "@/components/layout/Topbar";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Finny Guard",
  description: "Apprendre la finance et vérifier ses décisions virtuelles avec l'IA et Solana (Devnet)",
};

// Applique le thème choisi avant l'affichage (évite un flash clair → sombre).
const themeScript = `try{if(localStorage.getItem("finny-theme")==="dark")document.documentElement.classList.add("dark")}catch(e){}`;

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="fr"
      suppressHydrationWarning
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="min-h-full font-sans">
        <div className="mx-auto flex min-h-dvh max-w-[1600px] gap-4 p-2 sm:p-4">
          <Sidebar />
          <div className="flex min-w-0 flex-1 flex-col gap-6 rounded-3xl bg-card p-4 sm:p-6 lg:p-8">
            <Topbar />
            <main className="flex-1">
              <AuthGate>{children}</AuthGate>
            </main>
            <footer className="text-xs text-muted">
              Finny Guard est un outil pédagogique. Portefeuille strictement virtuel — aucune transaction réelle,
              aucun conseil en investissement.
            </footer>
          </div>
        </div>
      </body>
    </html>
  );
}
