import React, { useEffect, useState } from "react";
import { SafeAreaView, ScrollView, StatusBar, StyleSheet, Text, TouchableOpacity, View } from "react-native";

const API_URL = "https://fictional-carnival-5vpp9wgxqgp6hvrp6-8000.app.github.dev";

type Market = {
  symbol: string;
  display_name: string;
  status: string;
  bid: number | null;
  ask: number | null;
  time_utc: string | null;
  source: string;
};

function MarketCard({ market }: { market: Market }) {
  const connected = market.status === "connected";
  return <View style={styles.marketCard}>
    <View style={styles.marketLeft}>
      <Text style={styles.symbol}>{market.symbol}</Text>
      <Text style={styles.muted}>{market.display_name}</Text>
      <Text style={[styles.feed, { color: connected ? "#64D9C2" : "#F2C66D" }]}>{connected ? "VERIFIED QUOTE FEED" : "WAITING FOR MT5 FEED"}</Text>
    </View>
    <View style={styles.alignRight}>
      <Text style={styles.price}>{connected && market.bid !== null ? market.bid.toString() : "—"}</Text>
      <Text style={styles.muted}>{connected && market.ask !== null ? "Ask: " + market.ask : "No current quote"}</Text>
    </View>
  </View>;
}

export default function App() {
  const [markets, setMarkets] = useState<Market[]>([]);
  const [signals, setSignals] = useState<any[]>([]);
  const [apiStatus, setApiStatus] = useState("CHECKING");
  const [executionEnabled, setExecutionEnabled] = useState(false);
  const [monitoring, setMonitoring] = useState(true);
  const [alertsPreferred, setAlertsPreferred] = useState(true);
  const [lastChecked, setLastChecked] = useState("Not checked yet");

  useEffect(() => {
    let active = true;
    const refresh = async () => {
      try {
        // Treat the health endpoint as the connection test. A failure in an
        // optional data endpoint must not incorrectly mark the whole API offline.
        const healthResponse = await fetch(API_URL + "/health");
        if (!healthResponse.ok) throw new Error("Health endpoint unavailable");
        const health = await healthResponse.json();
        if (!active) return;
        setApiStatus(health.status === "ok" ? "CONNECTED" : "UNAVAILABLE");
        setExecutionEnabled(health.order_execution_enabled === true);

        const [marketsResult, signalsResult] = await Promise.allSettled([
          fetch(API_URL + "/api/markets"),
          fetch(API_URL + "/api/signals")
        ]);
        if (!active) return;

        if (marketsResult.status === "fulfilled" && marketsResult.value.ok) {
          const marketData: Market[] = await marketsResult.value.json();
          if (active) setMarkets(marketData);
        }
        if (signalsResult.status === "fulfilled" && signalsResult.value.ok) {
          const signalData = await signalsResult.value.json();
          if (active) setSignals(signalData.signals ?? []);
        }
        setLastChecked(new Date().toLocaleTimeString());
      } catch {
        if (!active) return;
        setApiStatus("UNREACHABLE");
        setLastChecked(new Date().toLocaleTimeString());
      }
    };
    refresh();
    const timer = setInterval(() => { if (monitoring) refresh(); }, 10000);
    return () => { active = false; clearInterval(timer); };
  }, [monitoring]);

  const connectedCount = markets.filter(m => m.status === "connected").length;

  return <SafeAreaView style={styles.safe}>
    <StatusBar barStyle="light-content" />
    <ScrollView contentContainerStyle={styles.container}>
      <Text style={styles.eyebrow}>XM MT5 • READ-ONLY DEMO</Text>
      <Text style={styles.title}>Trade Monitor</Text>
      <Text style={styles.subtitle}>GOLD and BTCUSD market monitoring from your Android phone.</Text>

      <View style={styles.hero}>
        <View>
          <Text style={styles.muted}>TRADING ENVIRONMENT</Text>
          <Text style={styles.heroTitle}>DEMO ONLY</Text>
          <Text style={styles.heroSub}>Order execution is locked off</Text>
        </View>
        <View style={styles.lock}><Text style={styles.lockText}>LOCKED</Text></View>
      </View>

      <View style={styles.connectionCard}>
        <View style={styles.row}>
          <Text style={styles.muted}>BACKEND API</Text>
          <Text style={[styles.connectionStatus, { color: apiStatus === "CONNECTED" ? "#64D9C2" : "#F2C66D" }]}>{apiStatus}</Text>
        </View>
        <View style={styles.row}>
          <Text style={styles.muted}>MARKET FEEDS</Text>
          <Text style={styles.value}>{connectedCount}/2 connected</Text>
        </View>
        <Text style={styles.muted}>Refresh: 10 seconds • Last check: {lastChecked}</Text>
      </View>

      <Text style={styles.section}>Markets</Text>
      {markets.length ? markets.map(market => <MarketCard key={market.symbol} market={market} />) : <View style={styles.marketCard}><Text style={styles.muted}>Waiting for market API response…</Text></View>}

      <Text style={styles.section}>Strategy monitor</Text>
      {signals.length ? signals.map(signal => <View key={signal.symbol} style={styles.panel}>
        <View style={styles.row}><Text style={styles.panelTitle}>{signal.symbol}</Text><Text style={styles.tag}>{signal.status}</Text></View>
        <Text style={styles.body}>H1 trend: {signal.h1_trend} • M15: {signal.m15_confirmation}</Text>
        <Text style={styles.muted}>{signal.reason}</Text>
        <Text style={styles.muted}>Monitoring only • No order execution</Text>
      </View>) : <View style={styles.panel}><Text style={styles.signal}>NO TRADE</Text><Text style={styles.body}>Waiting for strategy data from the demo MT5 bridge.</Text></View>}

      <Text style={styles.section}>Risk safeguards (proposed)</Text>
      <View style={styles.panel}>
        <View style={styles.row}><Text style={styles.body}>Risk per trade</Text><Text style={styles.value}>0.5% max</Text></View>
        <View style={styles.row}><Text style={styles.body}>Daily loss lockout</Text><Text style={styles.value}>2% max</Text></View>
        <View style={styles.row}><Text style={styles.body}>Concurrent positions</Text><Text style={styles.value}>2 max</Text></View>
        <Text style={styles.muted}>These are planned demo-test limits, not active broker-side controls. No orders can be placed from this app.</Text>
      </View>

      <Text style={styles.section}>Monitoring preferences</Text>
      <View style={styles.panel}>
        <View style={styles.preference}>
          <View style={{ flex: 1 }}>
            <Text style={styles.panelTitle}>Dashboard refresh</Text>
            <Text style={styles.muted}>Poll the backend every 10 seconds while enabled.</Text>
          </View>
          <TouchableOpacity style={monitoring ? styles.toggleOn : styles.toggleOff} onPress={() => setMonitoring(!monitoring)}><Text style={styles.toggleText}>{monitoring ? "ON" : "OFF"}</Text></TouchableOpacity>
        </View>
        <View style={styles.rule} />
        <View style={styles.preference}>
          <View style={{ flex: 1 }}>
            <Text style={styles.panelTitle}>Trade alert preference</Text>
            <Text style={styles.muted}>Local preference only. Push/Telegram delivery is not configured yet.</Text>
          </View>
          <TouchableOpacity style={alertsPreferred ? styles.toggleOn : styles.toggleOff} onPress={() => setAlertsPreferred(!alertsPreferred)}><Text style={styles.toggleText}>{alertsPreferred ? "ON" : "OFF"}</Text></TouchableOpacity>
        </View>
      </View>

      <View style={styles.safetyCard}>
        <Text style={styles.safetyTitle}>Safety status</Text>
        <Text style={styles.safetyText}>Order execution: {executionEnabled ? "ENABLED — STOP AND REVIEW" : "DISABLED"}</Text>
        <Text style={styles.safetyText}>No automated trades, order changes or closes are performed by this app.</Text>
      </View>
      <Text style={styles.footer}>Live quotes require the Windows XM MT5 read-only bridge. Strategy signals require candle-history ingestion. Notifications are not yet delivered. Real-money trading remains disabled.</Text>
    </ScrollView>
  </SafeAreaView>;
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: "#071426" },
  container: { padding: 20, paddingBottom: 42 },
  eyebrow: { color: "#64D9C2", fontSize: 11, fontWeight: "800", letterSpacing: 1.5, marginTop: 14 },
  title: { color: "#F5F8FF", fontSize: 30, fontWeight: "800", marginTop: 8 },
  subtitle: { color: "#91A4BC", fontSize: 14, marginTop: 6, marginBottom: 22 },
  hero: { backgroundColor: "#10233C", borderColor: "#1D3858", borderWidth: 1, borderRadius: 16, padding: 18, flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  heroTitle: { color: "#F5F8FF", fontSize: 22, fontWeight: "900", marginTop: 5 },
  heroSub: { color: "#91A4BC", fontSize: 11, marginTop: 4 },
  lock: { backgroundColor: "#153D39", borderRadius: 20, paddingHorizontal: 12, paddingVertical: 8 },
  lockText: { color: "#64D9C2", fontSize: 10, fontWeight: "900" },
  muted: { color: "#91A4BC", fontSize: 11, marginTop: 4 },
  connectionCard: { backgroundColor: "#10233C", borderRadius: 14, padding: 16, marginTop: 12 },
  row: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 10, marginBottom: 8 },
  connectionStatus: { fontSize: 14, fontWeight: "900" },
  value: { color: "#F5F8FF", fontSize: 12, fontWeight: "800" },
  section: { color: "#F5F8FF", fontSize: 18, fontWeight: "700", marginTop: 26, marginBottom: 12 },
  marketCard: { backgroundColor: "#10233C", borderRadius: 14, padding: 16, marginBottom: 10, flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  marketLeft: { flex: 1 }, symbol: { color: "#F5F8FF", fontSize: 16, fontWeight: "800" },
  alignRight: { alignItems: "flex-end", flex: 1 }, feed: { fontSize: 9, fontWeight: "900", marginTop: 8 },
  price: { color: "#F5F8FF", fontSize: 15, fontWeight: "800" },
  panel: { backgroundColor: "#10233C", borderRadius: 14, padding: 17 },
  signal: { color: "#F2C66D", fontSize: 13, fontWeight: "900" },
  tag: { color: "#F2C66D", borderColor: "#705A2B", borderWidth: 1, borderRadius: 8, paddingHorizontal: 8, paddingVertical: 4, fontSize: 9, fontWeight: "900" },
  body: { color: "#D5DFEC", fontSize: 12, lineHeight: 18, marginTop: 7 },
  panelTitle: { color: "#F5F8FF", fontSize: 12, fontWeight: "800" },
  bullet: { color: "#91A4BC", fontSize: 11, lineHeight: 19 },
  rule: { height: 1, backgroundColor: "#29415D", marginVertical: 13 },
  preference: { flexDirection: "row", alignItems: "center", gap: 12 },
  toggleOn: { backgroundColor: "#147D70", borderRadius: 10, paddingHorizontal: 15, paddingVertical: 9 },
  toggleOff: { backgroundColor: "#45566C", borderRadius: 10, paddingHorizontal: 15, paddingVertical: 9 },
  toggleText: { color: "#FFFFFF", fontSize: 10, fontWeight: "900" },
  safetyCard: { backgroundColor: "#321F2B", borderColor: "#70404B", borderWidth: 1, borderRadius: 14, padding: 16, marginTop: 20 },
  safetyTitle: { color: "#F2C66D", fontSize: 13, fontWeight: "900", marginBottom: 7 },
  safetyText: { color: "#F5DDE1", fontSize: 11, lineHeight: 17 },
  footer: { color: "#71869F", fontSize: 10, lineHeight: 16, marginTop: 20 }
});
