import type { FormEvent } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { signOut } from "../api";
import { useSession } from "../session";

const ADDRESS = /^0x[0-9a-f]{40}$/i;
const HASH = /^0x[0-9a-f]{64}$/i;

export function Layout() {
  const { user, network, networks, setNetwork } = useSession();
  const navigate = useNavigate();
  const { pathname } = useLocation();

  const search = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = event.currentTarget;
    const query = String(new FormData(form).get("q")).trim();
    if (!query) return;
    form.reset();
    if (ADDRESS.test(query)) navigate(`/address/${query.toLowerCase()}`);
    else if (HASH.test(query)) navigate(`/tx/${query.toLowerCase()}`);
    else navigate(`/search?q=${encodeURIComponent(query)}`);
  };

  return (
    <>
      <a className="skip" href="#content">
        Skip to content
      </a>
      <header className="top">
        <Link to="/" className="brand">
          ChainScope
        </Link>
        <nav>
          <NavLink to="/" end>
            Overview
          </NavLink>
          <NavLink to="/explore" className={pathname.startsWith("/address") ? "active" : undefined}>
            Explore
          </NavLink>
          <NavLink to="/alerts">Alerts</NavLink>
          <NavLink to="/watchlists">Watchlists</NavLink>
          <NavLink to="/investigations">Investigations</NavLink>
        </nav>
        <form role="search" onSubmit={search}>
          <input
            name="q"
            type="search"
            aria-label="Search"
            placeholder="Search an address, transaction or label"
            autoComplete="off"
          />
        </form>
        {networks.length > 1 ? (
          <select
            aria-label="Network"
            value={network.network_id}
            onChange={(e) => setNetwork(e.target.value)}
          >
            {networks.map((n) => (
              <option key={n.network_id} value={n.network_id}>
                {n.display_name}
              </option>
            ))}
          </select>
        ) : (
          <span className="muted network">{network.display_name}</span>
        )}
        <button className="quiet" onClick={() => void signOut()} title={user.email}>
          Sign out
        </button>
      </header>
      <main id="content" tabIndex={-1}>
        <Outlet />
      </main>
    </>
  );
}
