import { useState } from "react";
import { RiskContent } from "./RiskContent";
import type { RiskAnalytics } from "./risk-data";
import fixtureExamples from "./risk-sample-data.json";

// A subset of the examples in docs/hop-dong/mau/rui-ro.json packaged for offline demos.
const samples = fixtureExamples as { name: string; response: RiskAnalytics }[];

export default function RiskSamples() {
  const [sampleIndex, setSampleIndex] = useState(0);

  return (
    <>
      <p className="notice notice-info" role="note">Dữ liệu mô phỏng từ hợp đồng. Các số liệu thuộc danh mục mẫu.</p>
      <label className="field risk-sample-select">
        <span>Kịch bản mẫu</span>
        <select value={sampleIndex} onChange={event => setSampleIndex(Number(event.currentTarget.value))}>
          {samples.map(({ name }, index) => <option key={name} value={index}>{name}</option>)}
        </select>
      </label>
      <RiskContent key={sampleIndex} data={samples[sampleIndex].response} />
    </>
  );
}
