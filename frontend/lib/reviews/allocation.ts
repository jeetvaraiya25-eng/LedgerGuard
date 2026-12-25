/** Build invoice ids for a human approval from the case invoices, never from candidate record ids. */

export function approvalInvoiceIds(recordIds: string[], invoiceRecordIds: string[] | undefined): string[] | null {
  const invoices = (invoiceRecordIds ?? []).filter((item) => item.length > 0)
  if (recordIds.length === 0 || invoices.length !== 1) {
    return null
  }
  return recordIds.map(() => invoices[0])
}
