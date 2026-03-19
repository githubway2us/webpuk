// Variable Storage
let lastPrices = {
    btc: null,
    paxgUsd: null,
    goldBaht: null,
    selected: null
};
let currentTHB = 36.15; // ค่า Default เผื่อ API แลกเปลี่ยนล่ม
let selectedInterval = null;

// ========== 1. ดึงอัตราแลกเปลี่ยน (Real-time Exchange Rate) ==========
async function updateExchangeRate() {
    try {
        const res = await fetch('https://open.er-api.com/v6/latest/USD');
        const data = await res.json();
        if (data && data.rates && data.rates.THB) {
            currentTHB = data.rates.THB;
            console.log(`Current Rate: 1 USD = ${currentTHB} THB`);
        }
    } catch (e) {
        console.error("Exchange Rate Error:", e);
    }
}

// ========== 2. ฟังก์ชันหลัก: ดึงข้อมูลตลาด (BTC, PAXG) ==========
async function updateMarketData() {
    try {
        const symbols = encodeURIComponent('["BTCUSDT","PAXGUSDT"]');
        const res = await fetch(`https://api.binance.com/api/v3/ticker/price?symbols=${symbols}`);
        if (!res.ok) throw new Error('Binance API Busy');
        const data = await res.json();
        
        const prices = {};
        data.forEach(item => { prices[item.symbol] = parseFloat(item.price); });

        // อัปเดตราคา BTC
        if (prices.BTCUSDT) {
            renderPrice('btc-price', prices.BTCUSDT, lastPrices.btc, 'USD');
            lastPrices.btc = prices.BTCUSDT;
        }

        // คำนวณราคาทองคำ (PAXG)
        if (prices.PAXGUSDT) {
            const paxgUSD = prices.PAXGUSDT;
            const ozToGram = 31.1035;
            const thaiBahtWeight = 15.244;
            
            const pricePerGram = (paxgUSD * currentTHB) / ozToGram;
            const pricePerBaht = pricePerGram * thaiBahtWeight;

            renderPrice('gold-price-usd', paxgUSD, lastPrices.paxgUsd, 'USD');
            renderPrice('gold-price-per-baht', pricePerBaht, lastPrices.goldBaht, 'THB');
            
            lastPrices.paxgUsd = paxgUSD;
            lastPrices.goldBaht = pricePerBaht;
        }

    } catch (error) {
        console.error("Fetch Error:", error);
    }
}

// ========== 3. ระบบ Selector และดึงราคาเหรียญที่เลือก ==========
async function initCoinSelector() {
    try {
        const res = await fetch('https://api.binance.com/api/v3/ticker/price');
        const data = await res.json();
        const usdtPairs = data.filter(d => d.symbol.endsWith('USDT')).sort((a,b) => a.symbol.localeCompare(b.symbol));
        
        const select = document.getElementById('coin-select');
        if(!select) return;
        
        select.innerHTML = '<option value="">เลือกเหรียญเพื่อดูราคา...</option>';
        usdtPairs.forEach(pair => {
            const symbol = pair.symbol.replace('USDT', '');
            const option = document.createElement('option');
            option.value = pair.symbol;
            option.textContent = symbol;
            select.appendChild(option);
        });
    } catch (e) { console.error("Selector Error", e); }
}

async function fetchSelectedCoinPrice() {
    const symbol = document.getElementById('coin-select').value;
    if (!symbol) return;

    try {
        const res = await fetch(`https://api.binance.com/api/v3/ticker/price?symbol=${symbol}`);
        const data = await res.json();
        const price = parseFloat(data.price);
        
        // ถ้าราคาต่ำกว่า $1 ให้โชว์ทศนิยม 6 ตำแหน่ง (เหรียญซิ่ง) ถ้าสูงกว่าโชว์ 2 ตำแหน่ง
        const dec = price < 1 ? 6 : 2;
        renderPrice('selected-coin-price', price, lastPrices.selected, 'CUSTOM', dec);
        lastPrices.selected = price;
    } catch (e) { console.error("Selected Coin Error", e); }
}

// ========== 4. ฟังก์ชัน Render (เน้นอ่านง่าย สบายตา) ==========
function renderPrice(elementId, newValue, oldValue, type, dec = 2) {
    const el = document.getElementById(elementId);
    if (!el) return;

    let formatted;
    if (type === 'USD') {
        formatted = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(newValue);
    } else if (type === 'THB') {
        formatted = '฿' + Math.round(newValue).toLocaleString('th-TH');
    } else if (type === 'CUSTOM') {
        formatted = '$' + newValue.toLocaleString(undefined, { minimumFractionDigits: dec, maximumFractionDigits: dec });
    } else {
        formatted = newValue.toLocaleString('th-TH', { minimumFractionDigits: 2 });
    }

    el.textContent = formatted;

    if (oldValue !== null) {
        el.classList.remove('text-green-400', 'text-red-400');
        if (newValue > oldValue) el.classList.add('text-green-400');
        else if (newValue < oldValue) el.classList.add('text-red-400');
    }
}

// ========== 5. Event Listeners & Intervals ==========

// เมื่อเปลี่ยนเหรียญในช่องเลือก
document.getElementById('coin-select')?.addEventListener('change', () => {
    lastPrices.selected = null;
    fetchSelectedCoinPrice();
    if (selectedInterval) clearInterval(selectedInterval);
    selectedInterval = setInterval(fetchSelectedCoinPrice, 5000); // อัปเดตเหรียญที่เลือกทุก 5 วิ
});

// เริ่มทำงานครั้งแรก
updateExchangeRate();
updateMarketData();
initCoinSelector();

// ตั้งเวลาอัปเดตอัตโนมัติ
setInterval(updateExchangeRate, 300000); // อัปเดตค่าเงินบาททุก 5 นาที
setInterval(updateMarketData, 15000);    // อัปเดตราคาตลาดทุก 15 วินาที