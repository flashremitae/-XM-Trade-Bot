import React, { useState } from "react";
import { SafeAreaView, ScrollView, StatusBar, StyleSheet, Text, TouchableOpacity, View } from "react-native";

type Mode = "PAUSED" | "RUNNING" | "STOPPED";

function MarketCard({ symbol, name }: { symbol: string; name: string }) {
  return <View style={styles.marketCard}>
    <View><Text style={styles.symbol}>{symbol}</Text><Text style={styles.muted}>{name}</Text></View>
    <View style={styles.alignRight}><Text style={styles.price}>Waiting for feed</Text><Text style={styles.muted}>Market data not connected</Text></View>
  </View>;
}

export default function App() {
  const [mode, setMode] = useState<Mode>("PAUSED");
  return <SafeAreaView style={styles.safe}>
    <StatusBar barStyle="light-content" />
    <ScrollView contentContainerStyle={styles.container}>
      <Text style={styles.eyebrow}>XM MT5 • DEMO CONTROL</Text>
      <Text style={styles.title}>Trade Dashboard</Text>
      <Text style={styles.subtitle}>Monitor Gold and Bitcoin from your phone.</Text>
      <View style={styles.statusCard}>
        <View><Text style={styles.muted}>BOT STATUS</Text><Text style={styles.status}>{mode}</Text></View>
        <View style={styles.demoPill}><Text style={styles.demoText}>DEMO ONLY</Text></View>
      </View>
      <Text style={styles.section}>Markets</Text>
      <MarketCard symbol="GOLD" name="Gold / XAUUSD" />
      <MarketCard symbol="BTCUSD" name="Bitcoin / US Dollar" />
      <Text style={styles.section}>Trading signal</Text>
      <View style={styles.panel}>
        <Text style={styles.signal}>NO TRADE</Text>
        <Text style={styles.muted}>Waiting for a verified market-data connection.</Text>
        <View style={styles.rule} />
        <Text style={styles.muted}>Entry: —</Text><Text style={styles.muted}>Stop loss: —</Text><Text style={styles.muted}>Take profit: —</Text>
      </View>
      <Text style={styles.section}>Bot controls</Text>
      <View style={styles.controls}>
        <TouchableOpacity style={styles.primaryButton} onPress={() => setMode("RUNNING")}><Text style={styles.buttonText}>START</Text></TouchableOpacity>
        <TouchableOpacity style={styles.secondaryButton} onPress={() => setMode("PAUSED")}><Text style={styles.buttonText}>PAUSE</Text></TouchableOpacity>
        <TouchableOpacity style={styles.stopButton} onPress={() => setMode("STOPPED")}><Text style={styles.buttonText}>EMERGENCY STOP</Text></TouchableOpacity>
      </View>
      <Text style={styles.warning}>These controls currently change only the screen status. They do not start a trading process or send orders.</Text>
      <Text style={styles.footer}>MT5 connection, alerts, account metrics and trade history will be added in later stages.</Text>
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
  section: { color: "#F5F8FF", fontSize: 18, fontWeight: "700", marginTop: 26, marginBottom: 12 },
  marketCard: { backgroundColor: "#10233C", borderRadius: 14, padding: 16, marginBottom: 10, flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  symbol: { color: "#F5F8FF", fontSize: 16, fontWeight: "800" }, alignRight: { alignItems: "flex-end" },
  price: { color: "#F5F8FF", fontSize: 13, fontWeight: "700" }, panel: { backgroundColor: "#10233C", borderRadius: 14, padding: 18 },
  signal: { color: "#F2C66D", fontSize: 20, fontWeight: "900", marginBottom: 5 }, rule: { height: 1, backgroundColor: "#29415D", marginVertical: 14 },
  controls: { gap: 10 }, primaryButton: { backgroundColor: "#147D70", borderRadius: 12, padding: 15, alignItems: "center" },
  secondaryButton: { backgroundColor: "#29415D", borderRadius: 12, padding: 15, alignItems: "center" }, stopButton: { backgroundColor: "#8E3542", borderRadius: 12, padding: 15, alignItems: "center" },
  buttonText: { color: "#FFFFFF", fontSize: 13, fontWeight: "900", letterSpacing: 0.6 }, warning: { color: "#F2C66D", fontSize: 11, lineHeight: 17, marginTop: 14 },
  footer: { color: "#71869F", fontSize: 11, lineHeight: 17, marginTop: 24 }
});
