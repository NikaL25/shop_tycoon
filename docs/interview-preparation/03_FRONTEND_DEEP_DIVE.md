# 03. Глубокий разбор Frontend (`03_FRONTEND_DEEP_DIVE.md`)

---

## 1. Как запускается React-приложение (от HTML до первого пикселя)

### Уровень 1 — Простыми словами
Браузер открывает почти пустую страницу `index.html`, где есть один пустой блок `<div id="root">`. Скрипт `main.tsx` находит этот блок, подключает стили и «вставляет» внутрь главное приложение `App.tsx`. `App.tsx` включает общие сервисы (кэш данных и всплывающие уведомления) и рисует каркас `AppLayout.tsx`, внутри которого меняется нужный экран магазина.

### Уровень 2 — Техническая цепочка запуска

1. **`frontend/index.html`**:
   ```html
   <div id="root"></div>
   <script type="module" src="/src/main.tsx"></script>
   ```
2. **`frontend/src/main.tsx`** — настоящая точка входа:
   ```tsx
   import { StrictMode } from 'react'
   import { createRoot } from 'react-dom/client'
   import App from './App'
   import './index.css'
   import './App.css'

   const rootElement = document.getElementById('root')
   if (!rootElement) {
     throw new Error('Root element #root was not found in index.html.')
   }

   createRoot(rootElement).render(
     <StrictMode>
       <App />
     </StrictMode>
   )
   ```
   - Зачем проверка `if (!rootElement)`? Защита TypeScript (`HTMLElement | null` → `HTMLElement`) и понятная ошибка вместо молчаливого падения.
   - Зачем `<StrictMode>`? В dev-режиме React дополнительно проверяет чистоту компонентов и помогает рано находить баги с побочными эффектами.
3. **`frontend/src/App.tsx`** — корневая композиция провайдеров:
   ```tsx
   const queryClient = new QueryClient({
     defaultOptions: {
       queries: {
         staleTime: 10_000,
         retry: 1,
         refetchOnWindowFocus: false,
       },
     },
   })

   export default function App() {
     return (
       <QueryClientProvider client={queryClient}>
         <ToastProvider>
           <AppLayout />
         </ToastProvider>
       </QueryClientProvider>
     )
   }
   ```
   - `staleTime: 10_000` — данные считаются свежими 10 секунд, чтобы при переключении вкладок не дёргать лишний раз backend.
   - `retry: 1` — при кратковременном сетевом сбое делается 1 повтор.
   - `refetchOnWindowFocus: false` — отключает лишние перезапросы при возврате в окно браузера.

---

## 2. Навигация и макет (`frontend/src/components/layout/AppLayout.tsx`)

- **Подход к роутингу:** В проекте используется лёгкая state-навигация (`const [page, setPage] = useState(initialPage)`) с синхронизацией URL через `window.history.replaceState(..., '?page=' + next)`.
- **Почему так, а не `react-router-dom`?** В SPA с 10 вкладками без вложенных URL-маршрутов и без SSR state + query-параметр `?page=` сохраняет поддержку диплинков (например `/?page=finance`), перезагрузку на текущей вкладке и не тянет лишнюю зависимость. При необходимости перехода на многоуровневые URL (`/stores/2/operations/85`) легко подключить `react-router-dom`.
- **State внутри `AppLayout`:**
  - `page: string` — текущая активная страница (`dashboard`, `store`, `inventory`, `purchases`, `sales`, `finance`, `operations`, `automation`, `demand`, `progression`).
  - `selectedStoreId: number | null` — глобальный фильтр магазина (`null` = «All Stores», число = конкретный магазин). Передаётся как prop во все зависимые страницы!
  - `mobileMenuOpen: boolean` — управление выдвижным drawer-меню на экранах `< lg` (`1024px`).
- **Хуки:** `useStores()`, `useFinanceSummary(selectedStoreId)`, `useProgression()` — отображают живой баланс и текущий день прямо в футере сайдбара и в мобильной шапке.

---

## 3. Разбор React Hooks в реальном коде проекта

> На собеседовании часто спрашивают: «Покажи, где и зачем ты используешь хуки в проекте». Вот точная карта реальных вызовов:

### 3.1 `useState` — локальное состояние интерфейса
Используется во всех страницах для UI-контролов, которые не нужно хранить в PostgreSQL:
- `AppLayout.tsx`: `page`, `selectedStoreId`, `mobileMenuOpen`.
- `PurchasesPage.tsx`: `cart: Record<number, number>` (словарь `{ product_id: quantity }` для оптовой корзины), `supplierFilter`, `search`, `confirmOpen`.
- `SalesPage.tsx`: `basket: Record<number, number>`, `simDays`, `seed`.
- `InventoryPage.tsx` и `OperationsPage.tsx`: `search`, `category`, `stockStatus` / `opType`, `source`, `sortBy`, `sortDir`, `page`, `selectedOp` (открытие модалки деталей).
- `StoreWorldCanvas.tsx`: `selectedCategory: string | null` (какая полка в изометрическом магазине сейчас открыта в инспекторе).

### 3.2 `useMemo` — мемоизация производных вычислений
Реально используется в 3 местах, где пересчёт зависит от массива данных и корзины:
1. **`StoreWorldCanvas.tsx` (`categoryStats`):** группирует массив `inventory` по 5 категориям полок (`Beverages`, `Bakery`, `Snacks`, `Fresh Produce`, `Dairy`), считая суммарные остатки и количество low-stock позиций. Зависимость: `[inventory]`.
2. **`PurchasesPage.tsx` (`catalogItems` и `cartLines`):** фильтрует товары по поставщику/поиску и собирает строки корзины с подытогами (`subtotal`). Зависимости: `[invPage?.items, supplierFilter, search]` и `[cart, invPage?.items]`.
3. **`SalesPage.tsx` (`basketLines`):** собирает строки корзины покупателя и вычисляет флаг `exceedsStock: qty > item.quantity` для предупреждения до отправки запроса.

### 3.3 `useCallback` и `useContext` — стабильные ссылки и глобальный контекст
Реально используются в **`frontend/src/components/common/ToastProvider.tsx`**:
```tsx
const ToastContext = createContext<ToastContextValue | null>(null)

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([])

  const notify = useCallback((kind: ToastKind, title: string, description?: string) => {
    const id = Date.now() + Math.floor(Math.random() * 1000)
    setToasts((prev) => [...prev.slice(-3), { id, kind, title, description }])
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id))
    }, 4800)
  }, [])
  ...
}

export function useToast() {
  const ctx = useContext(ToastContext)
  if (!ctx) throw new Error('useToast must be used inside ToastProvider')
  return ctx
}
```
- Зачем `useCallback`? Чтобы функция `notify` сохраняла одну и ту же ссылку между рендерами и не провоцировала лишние перерендеры потребителей контекста.
- Зачем `prev.slice(-3)`? Чтобы на экране никогда не накапливалось больше 4 тостов одновременно.

### 3.4 Почему в проекте почти нет `useEffect`? (Отличный ответ для Middle-собеседования!)
В классических junior-проектах данные загружают через `useEffect(() => { fetch(...).then(setState) }, [])`, что приводит к багам: гонки запросов (race conditions), отсутствие кэша, ручные флаги `isLoading`/`error`, утечки при размонтировании.
В Shop Tycoon **всё серверное состояние перенесено в TanStack Query (`useQuery` / `useMutation`)**, поэтому ручной `useEffect` для HTTP-запросов вообще не нужен!

### 3.5 Кастомные хуки (`frontend/src/hooks/useShopData.ts`)
- **Хуки чтения (`useQuery`):** `useStores`, `useSuppliers`, `useProgression`, `useNetworkAnalytics`, `useFinanceSummary(storeId)`, `useDailyFinance(storeId)`, `useReconciliation(storeId)`, `useGameDays(limit)`.
  - Обрати внимание на ключи кэша: `['finance', 'summary', storeId ?? 'all']`. Когда пользователь меняет `selectedStoreId` в сайдбаре, ключ меняется — TanStack Query мгновенно достаёт данные из кэша или делает запрос с `?store_id=...`.
- **Хуки записи (`useMutation`):** `useRunSimulation`, `useCreatePurchase`, `useCreateSale`, `useCreateWithdrawal`, `useCreateExpense`, `useUpgradeStage`, `useCreateStore`.
  - Каждая мутация при `onSuccess` вызывает `useInvalidateAll()` (`qc.invalidateQueries()`).
  - **Почему инвалидация всего кэша?** В Shop Tycoon одна операция (например, продажа) одновременно меняет кассу, выручку, COGS, прибыль, склад, прогресс этапа, статус сверки, журнал операций и полки `StoreWorldCanvas`. Общая инвалидация гарантирует 100% согласованность всех экранов с сервером.

---

## 4. API-клиент и обработка ошибок (`frontend/src/services/api.ts`)

```ts
const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/+$/, '')

export class ApiClientError extends Error {
  code: string
  status: number
  details?: Record<string, unknown>
  ...
}
```
- Единая обобщённая функция `request<T>(path, init)`:
  1. Устанавливает `Content-Type: application/json`.
  2. Выполняет `fetch(`${API_BASE}${path}`)`.
  3. Если `!res.ok`, парсит стандартный JSON ошибки backend `{"error": {"code", "message", "details"}}` и выбрасывает типизированный `ApiClientError`.
  4. На странице в `onError` обработчик делает `err instanceof ApiClientError ? err.message : 'Error'` и показывает красный тост через `notify('error', ...)`.
- `buildQuery(params)` — аккуратно собирает `URLSearchParams`, пропуская `undefined`, `null` и пустые строки `''`.

---

## 5. Глубокий разбор ключевых компонентов

### 5.1 `StoreWorldCanvas.tsx` (`frontend/src/components/store/StoreWorldCanvas.tsx`)
- **Props:** `store?: Store`, `inventory: InventoryItem[]`, `currentDay: number`, `recentCustomers?: number`, `compact?: boolean`, `onNavigate?: (page: string) => void`.
- **State:** `selectedCategory: string | null`.
- **Как работает:**
  - Читает `level = store?.level ?? 1` и выбирает тему (`stageTheme`): янтарный уличный ларёк (Lvl 1, 3 полки), изумрудный магазин (Lvl 2, 5 полок, расширенный пол), фиолетовый флагман сети (Lvl 3, 2 кассы `CHECKOUT x2`).
  - Для каждой полки рисует от 0 до 6 цветных кубиков товара (`Math.min(6, Math.ceil(stat.qty / 5))`). Если `stat.qty === 0`, показывает пульсирующий бейдж `EMPTY`.
  - В зоне `STORAGE` рисует от 1 до 9 коробок пропорционально `totalUnits / 18`.
  - Анимированные покупатели используют двойной `<g>`: внешний `<g transform="translate(x, y)">` задаёт позицию в проходе, а внутренний `<g className="animate-walk-1">` анимирует ходьбу через CSS `@keyframes`, чтобы CSS `transform` не перебивал SVG-координаты.
  - Клик по любой полке открывает всплывающий инспектор реальных товаров этой категории с кнопками перехода в `purchases` («Restock») или `sales` («Sell»).

### 5.2 `ui.tsx` (`frontend/src/components/ui/ui.tsx`)
6 переиспользуемых примитивов без внешних UI-библиотек:
- `Card` — тёмная карточка с полупрозрачным стеклом и тонкой рамкой.
- `KpiCard` — карточка показателя с 5 цветовыми акцентами (`emerald`, `amber`, `violet`, `rose`, `sky`) и моноширинными цифрами `.font-mono-num`.
- `Badge` — статусная плашка.
- `Modal` — модальное окно с закрытием по клику на фон (overlay) и `e.stopPropagation()` внутри карточки.
- `ConfirmDialog` — обёртка над `Modal` для опасных или денежных подтверждений (оформление закупки, сброс прогноза спроса).
- `PaginationBar` — серверная пагинация (`Previous` / `Next`, текущая страница, общее число записей).

### 5.3 Таблицы, формы, графики и загрузочные состояния на страницах
- **Таблицы с поиском/фильтрами/сортировкой/пагинацией (`InventoryPage.tsx`, `OperationsPage.tsx`):** любое изменение фильтра сбрасывает `setPage(1)` (важная деталь UX, чтобы не оказаться на пустой 5-й странице после сужения фильтра!), а `queryKey` включает все параметры фильтрации, заставляя TanStack Query делать серверный запрос с новыми query params.
- **Графики (`Recharts`):**
  - `DashboardPage.tsx` — `BarChart` (Revenue / Expenses / Profit по дням).
  - `FinancePage.tsx` — `AreaChart` (Revenue / GrossProfit / NetProfit по дням).
  - `DemandPage.tsx` — `BarChart` (Baseline vs Adapted Daily Demand).
  - Все обёрнуты в `<ResponsiveContainer width="100%" height="100%">` для адаптивности.
- **Загрузочные состояния:** кнопки мутаций блокируются через `disabled={mutation.isPending}` с текстом `'Simulating...'` / `'Saving...'` / `'Processing...'`; таблицы показывают `'Loading inventory...'` при `isLoading`.
