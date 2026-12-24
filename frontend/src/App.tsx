import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { hasSession, onSessionEnd } from "./api";
import { Layout } from "./components/Layout";
import { SessionProvider } from "./session";
import { AddressPage } from "./pages/Address";
import { Alerts } from "./pages/Alerts";
import { Explore } from "./pages/Explore";
import { InvestigationPage } from "./pages/Investigation";
import { Investigations } from "./pages/Investigations";
import { Overview } from "./pages/Overview";
import { Search } from "./pages/Search";
import { SignIn } from "./pages/SignIn";
import { TransactionPage } from "./pages/Transaction";
import { Watchlists } from "./pages/Watchlists";

export function App() {
  const queryClient = useQueryClient();
  const [signedIn, setSignedIn] = useState(hasSession);

  useEffect(() => {
    onSessionEnd(() => {
      // The next person at this browser must not see cached data.
      queryClient.clear();
      setSignedIn(false);
    });
  }, [queryClient]);

  if (!signedIn) return <SignIn onSignedIn={() => setSignedIn(true)} />;

  return (
    <SessionProvider>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Overview />} />
          <Route path="explore" element={<Explore />} />
          <Route path="address/:address" element={<AddressPage />} />
          <Route path="tx/:hash" element={<TransactionPage />} />
          <Route path="alerts" element={<Alerts />} />
          <Route path="watchlists/:id?" element={<Watchlists />} />
          <Route path="investigations" element={<Investigations />} />
          <Route path="investigations/:id" element={<InvestigationPage />} />
          <Route path="search" element={<Search />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </SessionProvider>
  );
}
