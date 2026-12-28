import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ShoppingBag, Search, ShieldCheck, PackageCheck, Pill, Store, ArrowLeft } from 'lucide-react';
import { AppShell } from '../../components/layout/AppShell';
import { StatusBadge } from '../../components/shared/StatusBadge';
import { useApp } from '../../context/AppContext';
import { apiRequest } from '../../lib/api';

export function MyStorePage({ pharmacistMode = false }: { pharmacistMode?: boolean }) {
  const { user, toast } = useApp();
  const qc = useQueryClient();
  const [searchQ, setSearchQ] = useState('');
  const [areaFilter, setAreaFilter] = useState('Salt Lake');
  const [enquiryMed, setEnquiryMed] = useState('Atorvastatin 10mg');
  const [selectedRxId, setSelectedRxId] = useState('');
  const [deliveryAddress, setDeliveryAddress] = useState('14 Park Street, Kolkata');
  const [paymentMethod, setPaymentMethod] = useState<'ONLINE' | 'COD'>('ONLINE');

  const { data: catalog } = useQuery({
    queryKey: ['pharmacy-catalog', searchQ],
    queryFn: () => apiRequest(`/pharmacy/catalog${searchQ ? `?q=${encodeURIComponent(searchQ)}` : ''}`),
  });

  const { data: enquiries } = useQuery({
    queryKey: ['pharmacy-enquiries', user?.id],
    queryFn: () => apiRequest('/pharmacy/stock-enquiries'),
    enabled: !!user && (user.role === 'patient' || user.role === 'pharmacist'),
  });

  const { data: orders } = useQuery({
    queryKey: ['pharmacy-orders', user?.id],
    queryFn: () => apiRequest('/pharmacy/orders'),
    enabled: !!user && (user.role === 'patient' || user.role === 'pharmacist'),
  });

  const { data: myRxs } = useQuery({
    queryKey: ['pat-rxs-store'],
    queryFn: () => apiRequest('/patients/me/prescriptions'),
    enabled: user?.role === 'patient',
  });

  async function sendStockEnquiry(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest('/pharmacy/stock-enquiries', {
        method: 'POST',
        body: JSON.stringify({ medicine_names: [enquiryMed], area_filter: areaFilter }),
      });
      qc.invalidateQueries({ queryKey: ['pharmacy-enquiries'] });
      toast('Privacy-safe enquiry sent! Only medicine names were shared (no medical history).', 'success');
    } catch (err: any) {
      toast(err.message, 'error');
    }
  }

  async function placeQuickOrder(item: any) {
    if (user?.role !== 'patient') {
      toast('Please sign in as a Patient to place an order.', 'info');
      return;
    }
    try {
      await apiRequest('/pharmacy/orders', {
        method: 'POST',
        body: JSON.stringify({
          pharmacy_id: item.pharmacy_id,
          items: [{ inventory_id: item.id, quantity: 1 }],
          payment_method: paymentMethod,
          delivery_address: deliveryAddress,
          prescription_id: item.requires_prescription ? selectedRxId || undefined : undefined,
        }),
      });
      qc.invalidateQueries({ queryKey: ['pharmacy-orders'] });
      toast('Order placed! Simulated payment recorded.', 'success');
    } catch (err: any) {
      toast(err.message, 'error');
    }
  }

  async function pharmacistUpdateOrder(orderId: string, body: any) {
    try {
      await apiRequest(`/pharmacy/orders/${orderId}`, { method: 'PATCH', body: JSON.stringify(body) });
      qc.invalidateQueries({ queryKey: ['pharmacy-orders'] });
      toast('Order updated.', 'success');
    } catch (err: any) {
      toast(err.message, 'error');
    }
  }

  async function pharmacistRespondEnquiry(enqId: string, quotedTotal: number) {
    await apiRequest(`/pharmacy/stock-enquiries/${enqId}/respond`, {
      method: 'POST',
      body: JSON.stringify({ quoted_total: quotedTotal, availability_summary: 'Confirmed in stock for immediate dispatch/pickup.' }),
    });
    qc.invalidateQueries({ queryKey: ['pharmacy-enquiries'] });
    toast('Quoted response sent to patient.', 'success');
  }

  const navItems = [
    { label: 'Medicine Catalogue', to: '/pharmacy', icon: <ShoppingBag className="w-4 h-4" /> },
    { label: 'Pharmacist Portal', to: '/pharmacy/manage', icon: <Store className="w-4 h-4" /> },
    { label: 'Patient Login', to: '/auth/patient', icon: <Pill className="w-4 h-4" /> },
  ];

  return (
    <AppShell
      portalTitle="My Store — Pharmacy Portal"
      portalBadge={pharmacistMode ? 'Pharmacist Console' : 'Demo Inventory · Privacy-Safe Routing'}
      navItems={navItems}
    >
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Link to="/" className="text-xs text-slate-500 hover:text-[#17365D] inline-flex items-center gap-1">
            <ArrowLeft className="w-3.5 h-3.5" /> Home
          </Link>
          <span className="text-slate-300">/</span>
          <span className="text-sm font-bold text-[#17365D] dark:text-white">
            {pharmacistMode ? 'Pharmacist Verification & Order Management' : 'My Store Medicine Catalogue'}
          </span>
        </div>
        {!user && (
          <div className="flex gap-2">
            <Link to="/auth/patient" className="medth-btn-primary text-xs">Patient Sign In</Link>
            <Link to="/auth/pharmacy" className="medth-btn-outline text-xs">Pharmacist Login</Link>
          </div>
        )}
      </div>

      {/* Privacy-Preserving Routing Banner */}
      <div className="mb-6 p-4 rounded-xl bg-teal-50 dark:bg-teal-950/40 border border-teal-200 dark:border-teal-800 flex items-start gap-2.5 text-xs text-teal-900 dark:text-teal-200">
        <ShieldCheck className="w-5 h-5 text-[#159C91] shrink-0 mt-0.5" />
        <div>
          <strong>Privacy-Preserving Pharmacy Routing:</strong> Stock enquiries send <em>only medicine names</em> to selected pharmacies — never your full medical history. Rx-restricted medicines enforce backend pharmacist verification before dispatch.
        </div>
      </div>

      <div className="grid lg:grid-cols-12 gap-5">
        <div className="lg:col-span-8 space-y-5">
          {/* Search & Checkout Config */}
          <div className="medth-card p-4 flex flex-col sm:flex-row gap-3">
            <div className="relative flex-1">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
              <input value={searchQ} onChange={(e) => setSearchQ(e.target.value)} placeholder="Search brand, generic, or medicine name..." className="medth-input pl-9 text-xs" />
            </div>
            {user?.role === 'patient' && (
              <>
                <select value={selectedRxId} onChange={(e) => setSelectedRxId(e.target.value)} className="medth-input sm:w-44 text-xs">
                  <option value="">Attach Rx (for Rx items)</option>
                  {(myRxs || []).map((r: any) => <option key={r.id} value={r.id}>{r.rx_reference}</option>)}
                </select>
                <select value={paymentMethod} onChange={(e) => setPaymentMethod(e.target.value as 'ONLINE' | 'COD')} className="medth-input sm:w-28 text-xs">
                  <option value="ONLINE">Online (SIM)</option>
                  <option value="COD">COD</option>
                </select>
              </>
            )}
          </div>

          {/* Catalogue */}
          <div className="grid sm:grid-cols-2 gap-4">
            {(catalog || []).map((item: any) => (
              <div key={item.id} className="medth-card p-4 flex flex-col justify-between gap-3">
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-[11px] font-semibold text-[#159C91]">{item.pharmacy_name} ({item.pharmacy_area})</span>
                    {item.requires_prescription ? (
                      <span className="px-2 py-0.5 rounded bg-red-50 text-red-700 border border-red-200 text-[10px] font-bold">Rx Required</span>
                    ) : (
                      <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 text-[10px] font-bold">OTC</span>
                    )}
                  </div>
                  <h3 className="text-sm font-bold text-[#17365D] dark:text-white mt-1">{item.medicine_name}</h3>
                  <p className="text-xs text-slate-500">{item.brand_name} · Generic: {item.generic_name} · {item.strength}</p>
                </div>
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-base font-extrabold text-[#17365D] dark:text-white">₹{item.unit_price}</p>
                    <p className="text-[10px] text-slate-400">{item.stock_quantity} in stock (demo)</p>
                  </div>
                  {!pharmacistMode && (
                    <button onClick={() => placeQuickOrder(item)} disabled={!item.is_available} className="medth-btn-primary text-xs py-1.5 px-3">
                      Order Now
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>

          {/* Orders List (Patient & Pharmacist) */}
          {orders && (
            <div className="medth-card p-5 space-y-3">
              <h2 className="text-sm font-bold flex items-center gap-2"><PackageCheck className="w-4 h-4 text-[#159C91]" /> Orders & Rx Verification</h2>
              {orders.length === 0 ? (
                <p className="text-xs text-slate-500">No orders placed yet.</p>
              ) : (
                orders.map((o: any) => (
                  <div key={o.id} className="p-3 rounded-lg border border-slate-200 dark:border-slate-700 text-xs flex flex-col sm:flex-row justify-between gap-3">
                    <div>
                      <p className="font-mono font-bold">{o.order_number} · ₹{o.total_amount} ({o.payment_method})</p>
                      <p className="text-slate-500">{o.patient_name} → {o.pharmacy_name}</p>
                      <p className="text-[11px] mt-0.5">Rx Status: <strong>{o.rx_verified_status}</strong></p>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge status={o.order_status} />
                      {user?.role === 'pharmacist' && (
                        <>
                          {o.requires_rx_verification && o.rx_verified_status === 'pending' && (
                            <button onClick={() => pharmacistUpdateOrder(o.id, { rx_verified_status: 'verified' })} className="medth-btn-teal text-[11px] py-1 px-2">
                              Verify Rx
                            </button>
                          )}
                          <select
                            value={o.order_status}
                            onChange={(e) => pharmacistUpdateOrder(o.id, { order_status: e.target.value })}
                            className="text-xs border rounded px-2 py-1 bg-white dark:bg-slate-900 border-slate-300 dark:border-slate-700"
                          >
                            {['Confirmed', 'Processing', 'Dispatched', 'Delivered', 'Cancelled'].map((s) => (
                              <option key={s} value={s}>{s}</option>
                            ))}
                          </select>
                        </>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          )}
        </div>

        {/* Right Sidebar: Privacy-Safe Stock Enquiries */}
        <div className="lg:col-span-4 space-y-5">
          {user?.role === 'patient' && (
            <form onSubmit={sendStockEnquiry} className="medth-card p-5 space-y-3">
              <h3 className="text-sm font-bold text-[#17365D] dark:text-white">Privacy-Safe Stock Enquiry</h3>
              <input value={enquiryMed} onChange={(e) => setEnquiryMed(e.target.value)} placeholder="Medicine name" className="medth-input text-xs" required />
              <input value={areaFilter} onChange={(e) => setAreaFilter(e.target.value)} placeholder="Area (e.g., Salt Lake)" className="medth-input text-xs" />
              <input value={deliveryAddress} onChange={(e) => setDeliveryAddress(e.target.value)} placeholder="Delivery address (for checkout)" className="medth-input text-xs" />
              <button type="submit" className="medth-btn-teal w-full text-xs">Send Opt-In Stock Ping</button>
            </form>
          )}

          {enquiries && (
            <div className="medth-card p-5 space-y-3">
              <h3 className="text-sm font-bold">Stock Enquiries ({enquiries.length})</h3>
              {enquiries.map((e: any) => (
                <div key={e.id} className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 text-xs space-y-1">
                  <div className="flex justify-between">
                    <strong>{e.pharmacy_name}</strong>
                    <StatusBadge status={e.status} />
                  </div>
                  <p className="text-slate-500">{e.requested_items.join(', ')}</p>
                  <p className="text-[11px]">{e.availability_summary}</p>
                  {e.quoted_total && <p className="font-bold text-[#159C91]">Quote: ₹{e.quoted_total}</p>}
                  {user?.role === 'pharmacist' && e.status === 'pending' && (
                    <button onClick={() => pharmacistRespondEnquiry(e.id, e.quoted_total || 98)} className="medth-btn-primary text-[11px] py-1 px-2 mt-1">
                      Confirm Stock & Quote
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </AppShell>
  );
}
