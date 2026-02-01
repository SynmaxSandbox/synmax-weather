# Weather Dashboard Frontend

A modern React-based weather dashboard built with Next.js 14, featuring server-side rendering, real-time updates, and interactive data visualization for weather data across different regions and time periods.

## 🚀 Features

### Core Functionality
- **Real-time Weather Data**: Live updates with WebSocket connections
- **Multi-region Support**: Query and compare weather data across different geographic regions
- **Interactive Query Builder**: Advanced interface for building custom weather queries
- **Historical Data Analysis**: Time-series data visualization with customizable date ranges
- **Responsive Design**: Mobile-first design that works on all devices

### Pages & Features
- **Dashboard Home**: Overview with quick stats, featured regions, and recent queries
- **Regions Explorer**: Browse and filter regions with current weather conditions
- **Region Details**: Detailed view with historical data, current conditions, and statistics
- **Query Builder**: Advanced interface for multi-region, multi-variable queries
- **Compare Regions**: Side-by-side comparison of weather conditions

### Technical Features
- **Server-Side Rendering**: Fast initial page loads with Next.js App Router
- **Mock Data Support**: Development-friendly with realistic placeholder data
- **Type Safety**: Full TypeScript support with comprehensive type definitions
- **State Management**: React Query for server state, Zustand for client state
- **Error Handling**: Graceful error boundaries and fallback UI components

## 🛠️ Technology Stack

- **Framework**: Next.js 14 with App Router
- **Language**: TypeScript
- **Styling**: Tailwind CSS
- **State Management**: React Query + Zustand
- **Data Fetching**: Axios with mock data fallback
- **UI Components**: Custom components with Tailwind CSS
- **Development**: ESLint, Prettier, Hot reload

## 📦 Installation

### Prerequisites
- Node.js 20+ (managed via conda)
- npm 9+

### Setup

1. **Activate the conda environment**:
   ```bash
   conda activate weather-dashboard-frontend
   ```

2. **Install dependencies**:
   ```bash
   npm install
   ```

3. **Start the development server**:
   ```bash
   npm run dev
   ```

4. **Open your browser**:
   Navigate to [http://localhost:3000](http://localhost:3000)

## 🔧 Configuration

### Environment Variables

Create a `.env.local` file in the root directory:

```env
# API Configuration
WEATHER_DATA_API_URL=http://localhost:8000/api/v1
WEATHER_METRICS_API_URL=http://localhost:8001/api/v1
WEATHER_MODELS_API_URL=http://localhost:8002/api/v1

# WebSocket Configuration
WEBSOCKET_URL=ws://localhost:8000/ws

# Development Mode
NEXT_PUBLIC_USE_MOCK_DATA=true
NEXT_PUBLIC_DEBUG_MODE=true

# Map Configuration (for future use)
NEXT_PUBLIC_MAPBOX_ACCESS_TOKEN=your_mapbox_token_here

# Application Configuration
NEXT_PUBLIC_APP_NAME=Weather Dashboard
NEXT_PUBLIC_APP_VERSION=1.0.0
```

### Mock Data

The application includes comprehensive mock data for development:

- **Regions**: 10 sample regions (Houston, New York, Chicago, etc.)
- **Weather Data**: Realistic time-series data for temperature and wind speed
- **Current Conditions**: Live-like current weather readings

To switch to real API data, set `NEXT_PUBLIC_USE_MOCK_DATA=false` in your environment.

## 📁 Project Structure

```
app/
├── (dashboard)/              # Route group for dashboard layouts
│   ├── layout.tsx           # Shared dashboard layout with nav
│   ├── page.tsx             # Home/overview page
│   ├── regions/             # Region selection and management
│   │   ├── page.tsx         # List all regions
│   │   └── [regionId]/      # Dynamic region detail pages
│   │       └── page.tsx     # Region overview
│   ├── query/               # Advanced query builder
│   │   └── page.tsx
│   └── compare/             # Compare multiple regions
│       └── page.tsx
├── components/
│   ├── ui/                  # Reusable UI components
│   │   ├── Button.tsx
│   │   ├── Select.tsx
│   │   ├── DateRangePicker.tsx
│   │   └── LoadingSpinner.tsx
│   └── layout/
│       └── DashboardLayout.tsx
├── hooks/
│   ├── useRegions.ts        # Region data hooks
│   └── useWeatherData.ts    # Weather data hooks
├── lib/
│   ├── api-client.ts        # API client with mock data
│   ├── providers.tsx        # React Query provider
│   └── utils.ts             # Helper functions
├── types/
│   ├── weather.ts           # Weather data types
│   └── regions.ts           # Region types
└── mock-data/
    ├── regions.json         # Sample region data
    ├── weather-data.json    # Sample weather data
    └── current-conditions.json # Sample current conditions
```

## 🎯 Usage

### Basic Navigation

1. **Dashboard**: Overview of system status and featured regions
2. **Regions**: Browse and filter available regions
3. **Query**: Build custom weather data queries
4. **Compare**: Compare weather conditions across regions

### Query Builder

1. **Select Regions**: Choose one or more regions from the list
2. **Select Variables**: Pick weather variables (temperature, wind, etc.)
3. **Set Date Range**: Choose time period with presets or custom dates
4. **Choose Frequency**: Hourly, daily, weekly, or monthly data
5. **Execute**: Run the query and view results

### Region Details

- View current weather conditions
- Explore historical data with interactive charts
- Export data in CSV or JSON format
- Compare with other regions

## 🔄 API Integration

### Mock Data Mode (Default)

The application runs with realistic mock data that matches the weather-data API structure:

- **URMA Regional Stats**: Matches `URMARegionalStatsResponse` schema
- **Region Data**: Includes metadata, bounds, centroids, and statistics
- **Current Conditions**: Live-like weather readings

### Real API Mode

To connect to the actual weather-data API:

1. Set `NEXT_PUBLIC_USE_MOCK_DATA=false`
2. Ensure the weather-data service is running on the configured ports
3. The API client will automatically switch to real endpoints

### API Endpoints Used

- `GET /regions` - List all regions
- `GET /regions/{id}` - Get region details
- `POST /data/urma/regional-stats` - Query weather data
- `GET /data/observation/current/{regionId}` - Current conditions

## 🎨 Customization

### Adding New Components

1. Create component in `components/ui/` or appropriate subdirectory
2. Follow the existing pattern with TypeScript and Tailwind CSS
3. Export from the component file

### Adding New Pages

1. Create page in `app/` directory following Next.js App Router conventions
2. Use the `DashboardLayout` wrapper for consistent navigation
3. Implement responsive design with Tailwind CSS

### Styling

- Uses Tailwind CSS utility classes
- Custom components follow consistent design patterns
- Responsive breakpoints: `sm:`, `md:`, `lg:`, `xl:`

## 🚀 Deployment

### Build for Production

```bash
npm run build
```

### Start Production Server

```bash
npm start
```

### Docker Support

The project includes a `Dockerfile` for containerized deployment:

```bash
docker build -t weather-dashboard-frontend .
docker run -p 3000:3000 weather-dashboard-frontend
```

## 🧪 Development

### Available Scripts

- `npm run dev` - Start development server
- `npm run build` - Build for production
- `npm run start` - Start production server
- `npm run lint` - Run ESLint
- `npm run type-check` - Run TypeScript compiler

### Code Style

- **ESLint**: Configured with Next.js recommended rules
- **Prettier**: Code formatting (configured via ESLint)
- **TypeScript**: Strict mode enabled
- **Import Aliases**: Use `@/` for absolute imports

## 🔮 Future Enhancements

### Planned Features
- **Deck.gl Maps**: Interactive geographic visualizations
- **Real-time Charts**: WebSocket-powered live data updates
- **Advanced Analytics**: Statistical analysis tools
- **Export Capabilities**: PDF reports and data exports
- **User Preferences**: Customizable dashboard layouts

### Technical Improvements
- **Performance**: Virtual scrolling for large datasets
- **Caching**: Advanced caching strategies
- **Testing**: Comprehensive test suite
- **Accessibility**: WCAG compliance
- **PWA**: Progressive Web App features

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## 📄 License

This project is part of the Global Weather Forecasting Benchmark System.

## 🆘 Support

For questions or issues:

1. Check the existing documentation
2. Review the mock data structure
3. Examine the API client implementation
4. Create an issue with detailed information

---

**Note**: This frontend is designed to work with the weather-data API service. While it includes comprehensive mock data for development, it's optimized for integration with the full weather data pipeline.