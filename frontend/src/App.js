import { useState, useEffect } from "react";
import "@/App.css";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import axios from "axios";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { toast } from "sonner";
import { Receipt, History, Plus, Minus, Trash2, ShoppingCart, IndianRupee, FileText, TrendingUp } from "lucide-react";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

const BillingSystem = () => {
  const [menuItems, setMenuItems] = useState([]);
  const [cart, setCart] = useState([]);
  const [bills, setBills] = useState([]);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [selectedCategory, setSelectedCategory] = useState("all");
  const [showHistory, setShowHistory] = useState(false);
  const [selectedBill, setSelectedBill] = useState(null);
  const GST_RATE = 5;

  useEffect(() => {
    fetchMenuItems();
    fetchBills();
    fetchStats();
  }, []);

  const fetchMenuItems = async () => {
    try {
      const response = await axios.get(`${API}/menu`);
      if (response.data.length === 0) {
        await axios.post(`${API}/seed-menu`);
        const seededResponse = await axios.get(`${API}/menu`);
        setMenuItems(seededResponse.data);
      } else {
        setMenuItems(response.data);
      }
      setLoading(false);
    } catch (error) {
      console.error("Error fetching menu:", error);
      toast.error("Failed to load menu items");
      setLoading(false);
    }
  };

  const fetchBills = async () => {
    try {
      const response = await axios.get(`${API}/bills`);
      setBills(response.data);
    } catch (error) {
      console.error("Error fetching bills:", error);
    }
  };

  const fetchStats = async () => {
    try {
      const response = await axios.get(`${API}/stats`);
      setStats(response.data);
    } catch (error) {
      console.error("Error fetching stats:", error);
    }
  };

  const addToCart = (item) => {
    const existingItem = cart.find(cartItem => cartItem.item_id === item.id);
    if (existingItem) {
      setCart(cart.map(cartItem => 
        cartItem.item_id === item.id 
          ? { ...cartItem, quantity: cartItem.quantity + 1, total: (cartItem.quantity + 1) * cartItem.price }
          : cartItem
      ));
    } else {
      setCart([...cart, {
        item_id: item.id,
        item_name: item.name,
        category: item.category,
        price: item.price,
        quantity: 1,
        total: item.price
      }]);
    }
    toast.success(`${item.name} added to cart`);
  };

  const updateQuantity = (itemId, change) => {
    setCart(cart.map(item => {
      if (item.item_id === itemId) {
        const newQuantity = item.quantity + change;
        if (newQuantity <= 0) return null;
        return { ...item, quantity: newQuantity, total: newQuantity * item.price };
      }
      return item;
    }).filter(Boolean));
  };

  const removeFromCart = (itemId) => {
    setCart(cart.filter(item => item.item_id !== itemId));
    toast.info("Item removed from cart");
  };

  const calculateBill = () => {
    const subtotal = cart.reduce((sum, item) => sum + item.total, 0);
    const gstAmount = (subtotal * GST_RATE) / 100;
    const total = subtotal + gstAmount;
    return { subtotal, gstAmount, total };
  };

  const generateBill = async () => {
    if (cart.length === 0) {
      toast.error("Cart is empty!");
      return;
    }

    const { subtotal, gstAmount, total } = calculateBill();
    
    try {
      const response = await axios.post(`${API}/bills`, {
        items: cart,
        subtotal: parseFloat(subtotal.toFixed(2)),
        gst_amount: parseFloat(gstAmount.toFixed(2)),
        gst_percentage: GST_RATE,
        total: parseFloat(total.toFixed(2)),
        payment_method: "cash"
      });
      
      toast.success(`Bill ${response.data.bill_number} generated successfully!`);
      setSelectedBill(response.data);
      setCart([]);
      fetchBills();
      fetchStats();
    } catch (error) {
      console.error("Error generating bill:", error);
      toast.error("Failed to generate bill");
    }
  };

  const printBill = (bill) => {
    const printWindow = window.open('', '', 'height=600,width=400');
    printWindow.document.write(`
      <html>
        <head>
          <title>Bill ${bill.bill_number}</title>
          <style>
            body { font-family: monospace; padding: 20px; }
            .header { text-align: center; margin-bottom: 20px; border-bottom: 2px dashed #000; padding-bottom: 10px; }
            .item { display: flex; justify-content: space-between; margin: 5px 0; }
            .total-section { border-top: 2px dashed #000; margin-top: 10px; padding-top: 10px; }
            .grand-total { font-weight: bold; font-size: 16px; }
          </style>
        </head>
        <body>
          <div class="header">
            <h2>MILITARY HOTEL</h2>
            <p>Bill No: ${bill.bill_number}</p>
            <p>${new Date(bill.timestamp).toLocaleString()}</p>
          </div>
          <div>
            ${bill.items.map(item => `
              <div class="item">
                <span>${item.item_name} (${item.category}) x ${item.quantity}</span>
                <span>₹${item.total.toFixed(2)}</span>
              </div>
            `).join('')}
          </div>
          <div class="total-section">
            <div class="item">
              <span>Subtotal:</span>
              <span>₹${bill.subtotal.toFixed(2)}</span>
            </div>
            <div class="item">
              <span>GST (${bill.gst_percentage}%):</span>
              <span>₹${bill.gst_amount.toFixed(2)}</span>
            </div>
            <div class="item grand-total">
              <span>TOTAL:</span>
              <span>₹${bill.total.toFixed(2)}</span>
            </div>
          </div>
          <div style="text-align: center; margin-top: 20px; border-top: 2px dashed #000; padding-top: 10px;">
            <p>Thank you for your visit!</p>
          </div>
        </body>
      </html>
    `);
    printWindow.document.close();
    printWindow.print();
  };

  const filteredMenu = selectedCategory === "all" 
    ? menuItems 
    : menuItems.filter(item => item.category === selectedCategory);

  const { subtotal, gstAmount, total } = calculateBill();

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-screen">
        <div className="text-xl">Loading...</div>
      </div>
    );
  }

  return (
    <div className="billing-container">
      {/* Header */}
      <div className="billing-header">
        <div className="header-content">
          <div className="header-title">
            <Receipt className="header-icon" />
            <div>
              <h1 className="main-title">Military Hotel POS</h1>
              <p className="subtitle">Billing & Management System</p>
            </div>
          </div>
          <div className="header-actions">
            <Dialog open={showHistory} onOpenChange={setShowHistory}>
              <DialogTrigger asChild>
                <Button variant="outline" className="header-btn" data-testid="view-history-btn">
                  <History className="w-4 h-4" />
                  History
                </Button>
              </DialogTrigger>
              <DialogContent className="max-w-4xl max-h-[80vh]">
                <DialogHeader>
                  <DialogTitle>Bill History</DialogTitle>
                </DialogHeader>
                <ScrollArea className="h-[60vh]">
                  {bills.length === 0 ? (
                    <p className="text-center text-gray-500 py-8">No bills generated yet</p>
                  ) : (
                    <div className="space-y-3">
                      {bills.map(bill => (
                        <Card key={bill.id} className="hover:shadow-md transition-shadow" data-testid={`bill-item-${bill.bill_number}`}>
                          <CardContent className="p-4">
                            <div className="flex justify-between items-start">
                              <div>
                                <p className="font-semibold">{bill.bill_number}</p>
                                <p className="text-sm text-gray-600">
                                  {new Date(bill.timestamp).toLocaleString()}
                                </p>
                                <p className="text-sm mt-2">
                                  {bill.items.length} item(s)
                                </p>
                              </div>
                              <div className="text-right">
                                <p className="text-xl font-bold text-green-600">₹{bill.total.toFixed(2)}</p>
                                <Button 
                                  size="sm" 
                                  variant="outline" 
                                  className="mt-2"
                                  onClick={() => printBill(bill)}
                                  data-testid={`print-bill-${bill.bill_number}`}
                                >
                                  <FileText className="w-3 h-3 mr-1" />
                                  Print
                                </Button>
                              </div>
                            </div>
                          </CardContent>
                        </Card>
                      ))}
                    </div>
                  )}
                </ScrollArea>
              </DialogContent>
            </Dialog>
          </div>
        </div>
      </div>

      {/* Stats Cards */}
      {stats && (
        <div className="stats-grid">
          <Card className="stat-card">
            <CardContent className="stat-content">
              <div className="stat-icon" style={{background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)'}}>
                <TrendingUp className="w-5 h-5 text-white" />
              </div>
              <div>
                <p className="stat-label">Total Revenue</p>
                <p className="stat-value" data-testid="total-revenue">₹{stats.total_revenue.toFixed(2)}</p>
              </div>
            </CardContent>
          </Card>
          <Card className="stat-card">
            <CardContent className="stat-content">
              <div className="stat-icon" style={{background: 'linear-gradient(135deg, #f093fb 0%, #f5576c 100%)'}}>
                <Receipt className="w-5 h-5 text-white" />
              </div>
              <div>
                <p className="stat-label">Total Bills</p>
                <p className="stat-value" data-testid="total-bills">{stats.total_bills}</p>
              </div>
            </CardContent>
          </Card>
          <Card className="stat-card">
            <CardContent className="stat-content">
              <div className="stat-icon" style={{background: 'linear-gradient(135deg, #4facfe 0%, #00f2fe 100%)'}}>
                <IndianRupee className="w-5 h-5 text-white" />
              </div>
              <div>
                <p className="stat-label">Today's Revenue</p>
                <p className="stat-value" data-testid="today-revenue">₹{stats.today_revenue.toFixed(2)}</p>
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {/* Main Content */}
      <div className="main-content">
        {/* Menu Section */}
        <div className="menu-section">
          <Card className="menu-card">
            <CardHeader>
              <CardTitle className="flex items-center justify-between">
                <span>Menu Items</span>
                <Tabs value={selectedCategory} onValueChange={setSelectedCategory} className="category-tabs">
                  <TabsList>
                    <TabsTrigger value="all" data-testid="category-all">All</TabsTrigger>
                    <TabsTrigger value="veg" data-testid="category-veg">Veg</TabsTrigger>
                    <TabsTrigger value="non-veg" data-testid="category-nonveg">Non-Veg</TabsTrigger>
                  </TabsList>
                </Tabs>
              </CardTitle>
            </CardHeader>
            <CardContent>
              <ScrollArea className="menu-scroll">
                <div className="menu-grid">
                  {filteredMenu.map(item => (
                    <Card 
                      key={item.id} 
                      className="menu-item-card"
                      onClick={() => addToCart(item)}
                      data-testid={`menu-item-${item.name.toLowerCase().replace(/\s+/g, '-')}`}
                    >
                      <CardContent className="menu-item-content">
                        <div className="flex justify-between items-start mb-2">
                          <h3 className="menu-item-name">{item.name}</h3>
                          <Badge 
                            variant={item.category === 'veg' ? 'default' : 'destructive'}
                            className="menu-badge"
                          >
                            {item.category === 'veg' ? '🟢 Veg' : '🔴 Non-Veg'}
                          </Badge>
                        </div>
                        <div className="flex justify-between items-center mt-3">
                          <p className="menu-price">₹{item.price.toFixed(2)}</p>
                          <Button size="sm" className="add-btn" data-testid={`add-to-cart-${item.name.toLowerCase().replace(/\s+/g, '-')}`}>
                            <Plus className="w-4 h-4" />
                          </Button>
                        </div>
                      </CardContent>
                    </Card>
                  ))}
                </div>
              </ScrollArea>
            </CardContent>
          </Card>
        </div>

        {/* Cart Section */}
        <div className="cart-section">
          <Card className="cart-card">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <ShoppingCart className="w-5 h-5" />
                Current Bill
              </CardTitle>
            </CardHeader>
            <CardContent>
              {cart.length === 0 ? (
                <div className="empty-cart">
                  <ShoppingCart className="w-16 h-16 text-gray-300" />
                  <p className="text-gray-500 mt-4">Cart is empty</p>
                  <p className="text-sm text-gray-400">Add items from menu</p>
                </div>
              ) : (
                <>
                  <ScrollArea className="cart-items-scroll">
                    <div className="space-y-3">
                      {cart.map(item => (
                        <div key={item.item_id} className="cart-item" data-testid={`cart-item-${item.item_name.toLowerCase().replace(/\s+/g, '-')}`}>
                          <div className="cart-item-info">
                            <p className="cart-item-name">{item.item_name}</p>
                            <p className="cart-item-price">₹{item.price.toFixed(2)} each</p>
                          </div>
                          <div className="cart-item-actions">
                            <div className="quantity-controls">
                              <Button 
                                size="sm" 
                                variant="outline" 
                                onClick={() => updateQuantity(item.item_id, -1)}
                                className="quantity-btn"
                                data-testid={`decrease-qty-${item.item_name.toLowerCase().replace(/\s+/g, '-')}`}
                              >
                                <Minus className="w-3 h-3" />
                              </Button>
                              <span className="quantity" data-testid={`quantity-${item.item_name.toLowerCase().replace(/\s+/g, '-')}`}>{item.quantity}</span>
                              <Button 
                                size="sm" 
                                variant="outline" 
                                onClick={() => updateQuantity(item.item_id, 1)}
                                className="quantity-btn"
                                data-testid={`increase-qty-${item.item_name.toLowerCase().replace(/\s+/g, '-')}`}
                              >
                                <Plus className="w-3 h-3" />
                              </Button>
                            </div>
                            <div className="cart-item-total">
                              <span className="total-price" data-testid={`item-total-${item.item_name.toLowerCase().replace(/\s+/g, '-')}`}>₹{item.total.toFixed(2)}</span>
                              <Button 
                                size="sm" 
                                variant="ghost" 
                                onClick={() => removeFromCart(item.item_id)}
                                className="delete-btn"
                                data-testid={`remove-item-${item.item_name.toLowerCase().replace(/\s+/g, '-')}`}
                              >
                                <Trash2 className="w-4 h-4" />
                              </Button>
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  </ScrollArea>

                  <Separator className="my-4" />

                  <div className="bill-summary">
                    <div className="summary-row">
                      <span>Subtotal:</span>
                      <span data-testid="subtotal">₹{subtotal.toFixed(2)}</span>
                    </div>
                    <div className="summary-row">
                      <span>GST ({GST_RATE}%):</span>
                      <span data-testid="gst-amount">₹{gstAmount.toFixed(2)}</span>
                    </div>
                    <Separator className="my-2" />
                    <div className="summary-row total-row">
                      <span>Total:</span>
                      <span data-testid="total-amount">₹{total.toFixed(2)}</span>
                    </div>
                  </div>

                  <Button 
                    className="generate-bill-btn" 
                    onClick={generateBill}
                    data-testid="generate-bill-btn"
                  >
                    <Receipt className="w-4 h-4 mr-2" />
                    Generate Bill
                  </Button>
                </>
              )}
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Bill Preview Dialog */}
      {selectedBill && (
        <Dialog open={!!selectedBill} onOpenChange={() => setSelectedBill(null)}>
          <DialogContent className="max-w-md">
            <DialogHeader>
              <DialogTitle>Bill Generated Successfully!</DialogTitle>
            </DialogHeader>
            <div className="bill-preview">
              <div className="text-center mb-4">
                <h3 className="text-2xl font-bold">MILITARY HOTEL</h3>
                <p className="text-sm text-gray-600">Bill No: {selectedBill.bill_number}</p>
                <p className="text-xs text-gray-500">{new Date(selectedBill.timestamp).toLocaleString()}</p>
              </div>
              <Separator className="my-3" />
              <div className="space-y-2">
                {selectedBill.items.map((item, idx) => (
                  <div key={idx} className="flex justify-between text-sm">
                    <span>{item.item_name} x {item.quantity}</span>
                    <span>₹{item.total.toFixed(2)}</span>
                  </div>
                ))}
              </div>
              <Separator className="my-3" />
              <div className="space-y-1 text-sm">
                <div className="flex justify-between">
                  <span>Subtotal:</span>
                  <span>₹{selectedBill.subtotal.toFixed(2)}</span>
                </div>
                <div className="flex justify-between">
                  <span>GST ({selectedBill.gst_percentage}%):</span>
                  <span>₹{selectedBill.gst_amount.toFixed(2)}</span>
                </div>
                <div className="flex justify-between font-bold text-lg mt-2">
                  <span>Total:</span>
                  <span>₹{selectedBill.total.toFixed(2)}</span>
                </div>
              </div>
              <Button 
                className="w-full mt-4" 
                onClick={() => printBill(selectedBill)}
                data-testid="print-generated-bill-btn"
              >
                <FileText className="w-4 h-4 mr-2" />
                Print Bill
              </Button>
            </div>
          </DialogContent>
        </Dialog>
      )}
    </div>
  );
};

function App() {
  return (
    <div className="App">
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<BillingSystem />} />
        </Routes>
      </BrowserRouter>
    </div>
  );
}

export default App;