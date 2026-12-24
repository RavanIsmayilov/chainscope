import { Link } from "react-router-dom";
import { shortHex } from "../format";

export function AddressLink({ address }: { address: string }) {
  return (
    <Link to={`/address/${address}`} title={address} className="hex">
      {shortHex(address)}
    </Link>
  );
}
