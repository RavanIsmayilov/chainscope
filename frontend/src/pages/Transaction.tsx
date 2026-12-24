import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router-dom";
import { api } from "../api";
import { AddressLink } from "../components/AddressLink";
import { ErrorNote, Loading } from "../components/Feedback";
import { dateTime, formatEther, timeAgo } from "../format";
import { useSession } from "../session";
import type { TransactionDetail } from "../types";

export function TransactionPage() {
  const { hash } = useParams();
  const { network } = useSession();
  const { data, error } = useQuery({
    queryKey: ["transaction", network.network_id, hash],
    queryFn: () => api.get<TransactionDetail>(`/transactions/${network.network_id}/${hash}`),
  });
  if (error) return <ErrorNote error={error} />;
  if (!data) return <Loading />;
  const { transaction: tx, receipt, confirmations } = data;
  const symbol = network.native_currency_symbol;

  return (
    <div className="page narrow">
      <h1>
        {formatEther(tx.value, symbol)}
        {tx.failed && <span className="failed"> not sent, the transaction failed</span>}
      </h1>
      <dl className="record">
        <div>
          <dt>From</dt>
          <dd>
            <AddressLink address={tx.from_address} />
          </dd>
        </div>
        <div>
          <dt>To</dt>
          <dd>{tx.to_address ? <AddressLink address={tx.to_address} /> : "New contract"}</dd>
        </div>
        <div>
          <dt>Time</dt>
          <dd>
            {dateTime(tx.occurred_at)}, {timeAgo(tx.occurred_at)}
          </dd>
        </div>
        <div>
          <dt>Block</dt>
          <dd>
            {tx.block_number.toLocaleString("en")}, {confirmations.toLocaleString("en")} confirmations
          </dd>
        </div>
        {receipt && (
          <div>
            <dt>Fee</dt>
            <dd>{formatEther(receipt.transaction_fee, symbol)}</dd>
          </div>
        )}
        <div>
          <dt>Transaction</dt>
          <dd className="wrap">{tx.tx_hash}</dd>
        </div>
      </dl>
    </div>
  );
}
