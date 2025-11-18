// 공통 상수 및 유틸리티 함수
const FINNHUB_API_KEY = "d4dh2qhr01qovljppfi0d4dh2qhr01qovljppfig";
const FINNHUB_QUOTE_URL = "https://finnhub.io/api/v1/quote";

// 로컬스토리지 헬퍼 함수
const StorageHelper = {
  get: (key, defaultValue = null) => {
    try {
      const item = localStorage.getItem(key);
      return item ? JSON.parse(item) : defaultValue;
    } catch (e) {
      console.error(`Failed to parse ${key} from localStorage:`, e);
      return defaultValue;
    }
  },
  
  set: (key, value) => {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch (e) {
      console.error(`Failed to save ${key} to localStorage:`, e);
    }
  }
};

// Finnhub API 호출 함수
async function fetchStockQuote(ticker) {
  try {
    const url = `${FINNHUB_QUOTE_URL}?symbol=${ticker}&token=${FINNHUB_API_KEY}`;
    const response = await fetch(url);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    return {
      price: data.c,
      change: data.d || 0,
      changePercent: data.dp || 0,
      marketTime: data.t || 0
    };
  } catch (error) {
    console.error(`Failed to fetch quote for ${ticker}:`, error);
    return null;
  }
}

// 여러 종목 가격을 배치로 가져오기
async function fetchStockQuotesBatch(tickers) {
  const promises = tickers.map(ticker => 
    fetchStockQuote(ticker).then(quote => ({ ticker, quote }))
  );
  const results = await Promise.all(promises);
  return results.reduce((acc, { ticker, quote }) => {
    if (quote) acc[ticker] = quote;
    return acc;
  }, {});
}

// 포트폴리오 총액 계산
function calculatePortfolioTotal(stocks, sharesData) {
  return stocks.reduce((total, item) => {
    const shares = sharesData[item.ticker] !== undefined 
      ? sharesData[item.ticker] 
      : (item.shares || 0);
    if (item.price && shares > 0) {
      total += shares * item.price;
    }
    return total;
  }, 0);
}

// 금액 포맷팅
function formatCurrency(amount, currency = "USD") {
  const symbol = currency === "USD" ? "$" : "";
  return `${symbol}${Number(amount).toFixed(2)}`;
}




