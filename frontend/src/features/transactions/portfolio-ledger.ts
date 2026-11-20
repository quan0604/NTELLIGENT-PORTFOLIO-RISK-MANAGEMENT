import { getAllTransactions, getHoldings } from "../../api/resources";
import type { Holdings, Transaction } from "../../api/types";
import { sortTransactions } from "./transaction-model";

export interface PortfolioLedgerSnapshot {
  transactions: Transaction[];
  holdings: Holdings;
}

export async function loadPortfolioLedger(
  portfolioId: string,
  signal: AbortSignal | undefined,
  onTransactionCountConfirmed: (count: number) => void,
): Promise<PortfolioLedgerSnapshot | null> {
  const [transactionItems, holdings] = await Promise.all([
    getAllTransactions(portfolioId, signal),
    getHoldings(portfolioId, signal),
  ]);

  if (signal?.aborted) return null;

  const transactions = sortTransactions(transactionItems);
  onTransactionCountConfirmed(transactions.length);
  return { transactions, holdings };
}
