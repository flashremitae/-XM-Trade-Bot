import React, { useEffect, useState } from "react";
import { SafeAreaView, ScrollView, StatusBar, StyleSheet, Text, TouchableOpacity, View } from "react-native";

const API_URL = "https://fictional-carnival-5vpp9wgxqgp6hvrp6-8000.app.github.dev";

type Mode = "PAUSED" | "RUNNING" | "STOPPED";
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
      <Text style={styles.source}>{connected ? "LIVE FEED" : "FEED DISCONNECTED"}</Text>
    </View>
    <View style={styles.alignRight}>
      <Text style={styles.price}>{connected && market.bid !== null ? market.bid.toString() : "Waiting for feed"}</Text>
      <Text style={styles.muted}>{connected && market.ask !== null ? "Ask: " + market.ask : "No verified quote"}</Text>
    </View>
  </View>;
}

export default function App() {
  const [mode, setMode] = useState<Mode>("PAUSED");
  const [markets, setMarkets] = useState<Market[]>([]);
  const [apiStatus, setApiStatus] = useState("CHECKING");
  const [lastChecked, setLastChecked] = useState("Not checked yet");

  useEffect(() => {
    let active = true;
    const refresh = async () => {
      try {
        const [healthResponse, marketsResponse] = await Promise.all([
          fetch(API_URL + "/health"),
          fetch(API_URL + "/api/markets")
        ]);
        if (!healthResponse.ok || !marketsResponse.ok) throw new Error("API request failed");
        const health = await healthResponse.json();
        const marketData: Market[] = await marketsResponse.json();
        if (!active) return;
        setApiStatus(health.status === "ok" ? "CONNECTED" : "UNAVAILABLE");
        setMarkets(marketData);
        setLastChecked(new Date().toLocaleTimeString());
      } catch {
        if (!active) return;
        setApiStatus("UNREACHABLE");
        setLastChecked(new Date().toLocaleTimeString());
      }
    };
    refresh();
    const timer = setInterval(refresh, 10000);
    return () => { active = false; clearInterval(timer); };
  }, []);

  return <SafeAreaView style={styles.safe}>
    <StatusBar barStyle="light-content" />
    <ScrollView contentContainerStyle={styles.container}>
      <Text style={styles.eyebrow}>XM MT5 • DEMO CONTROL</Text>
      <Text style={styles.title}>Trade Dashboard</Text>
      <Text style={styles.subtitle}>Monitor Gold and Bitcoin from your phone.</Text>
      <View style={styles.statusCard}>
        <View><Text style={styles.muted}>LOCAL DASHBOARD MODE</Text><Text style={styles.status}>{mode}</Text></View>
        <View style={styles.demoPill}><Text style={styles.demoText}>DEMO ONLY</Text></View>
      </View>
      <View style={styles.connectionCard}>
        <Text style={styles.muted}>BACKEND API</Text>
        <Text style={styles.connectionStatus}>{apiStatus}</Text>
        <Text style={styles.muted}>Auto-refresh: every 10 seconds • Last check: {lastChecked}</Text>
      </View>
      <Text style={styles.section}>Markets</Text>
      {markets.length ? markets.map(market => <MarketCard key={market.symbol} market={market} />) : <View style={styles.marketCard}><Text style={styles.muted}>Waiting for market API response…</Text></View>}
      <Text style={styles.section}>Trading signal</Text>
      <View style={styles.panel}>
        <Text style={styles.signal}>NO TRADE</Text>
        <Text style={styles.muted}>Trading is disabled. A verified XM MT5 bridge and tested strategy are still required.</Text>
        <View style={styles.rule} />
        <Text style={styles.muted}>Entry: —</Text><Text style={styles.muted}>Stop loss: —</Text><Text style={styles.muted}>Take profit: —</Text>
      </View>
      <Text style={styles.section}>Screen controls (not connected)</Text>
      <View style={styles.controls}>
        <TouchableOpacity style={styles.primaryButton} onPress={() => setMode("RUNNING")}><Text style={styles.buttonText}>START SCREEN STATE</Text></TouchableOpacity>
        <TouchableOpacity style={styles.secondaryButton} onPress={() => setMode("PAUSED")}><Text style={styles.buttonText}>PAUSE SCREEN STATE</Text></TouchableOpacity>
        <TouchableOpacity style={styles.stopButton} onPress={() => setMode("STOPPED")}><Text style={styles.buttonText}>EMERGENCY STOP (SCREEN ONLY)</Text></TouchableOpacity>
      </View>
      <Text style={styles.warning}>Important: these buttons only change the label on this screen. They do not start or stop a bot and cannot place or close trades.</Text>
      <Text style={styles.footer}>Live quotes, Telegram alerts and trade execution are not active. Real-money trading remains disabled.</Text>
    </ScrollView>
  </SafeAreaView>;
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: "#071426" }, container: { padding: 20, paddingBottom: 42 },
  eyebrow: { color: "#64D9C2", fontSize: 11, fontWeight: "800", letterSpacing: 1.5, marginTop: 14 },
  title: { color: "#F5F8FF", fontSize: 30, fontWeight: "800", marginTop: 8 },
  subtitle: { color: "#91A4BC", fontSize: 14, marginTop: 6, marginBottom: 22 },
  statusCard: { backgroundColor: "#10233C", borderColor: "#1D3858", borderWidth: 1, borderRadius: 16, padding: 18, flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  muted: { color: "#91A4BC", fontSize: 12, marginTop: 4 }, status: { color: "#F5F8FF", fontSize: 21, fontWeight: "800", marginTop: 5 },
  demoPill: { backgroundColor: "#153D39", borderRadius: 20, paddingHorizontal: 12, paddingVertical: 7 }, demoText: { color: "#64D9C2", fontSize: 10, fontWeight: "800" },
  connectionCard: { backgroundColor: "#10233C", borderRadius: 14, padding: 16, marginTop: 12 },
  connectionStatus: { color: "#64D9C2", fontSize: 18, fontWeight: "900", marginTop: 5 },
  section: { color: "#F5F8FF", fontSize: 18, fontWeight: "700", marginTop: 26, marginBottom: 12 },
  marketCard: { backgroundColor: "#10233C", borderRadius: 14, padding: 16, marginBottom: 10, flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  marketLeft: { flex: 1 }, symbol: { color: "#F5F8FF", fontSize: 16, fontWeight: "800" }, alignRight: { alignItems: "flex-end", flex: 1 },
  source: { color: "#F2C66D", fontSize: 9, fontWeight: "800", marginTop: 8 }, price: { color: "#F5F8FF", fontSize: 13, fontWeight: "700" },
  panel: { backgroundColor: "#10233C", borderRadius: 14, padding: 18 },
  signal: { color: "#F2C66D", fontSize: 20, fontWeight: "900", marginBottom: 5 }, rule: { height: 1, backgroundColor: "#29415D", marginVertical: 14 },
  controls: { gap: 10 }, primaryButton: { backgroundColor: "#147D70", borderRadius: 12, padding: 15, alignItems: "center" },
  secondaryButton: { backgroundColor: "#29415D", borderRadius: 12, padding: 15, alignItems: "center" }, stopButton: { backgroundColor: "#8E3542", borderRadius: 12, padding: 15, alignItems: "center" },
  buttonText: { color: "#FFFFFF", fontSize: 13, fontWeight: "900", letterSpacing: 0.4 }, warning: { color: "#F2C66D", fontSize: 11, lineHeight: 17, marginTop: 14 },
  footer: { color: "#71869F", fontSize: 11, lineHeight: 17, marginTop: 24 }
});
