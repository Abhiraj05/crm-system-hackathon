import "./globals.css";

export const metadata = {
  title: "Commerce CRM",
  description:
    "Customer relationships, WooCommerce orders, and AI-powered communication.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
