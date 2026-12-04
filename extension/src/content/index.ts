import { scan } from "../detectors/index";

console.log("Shadow AI loaded on", location.hostname);
console.log("Shadow AI scan test:", scan("hello"));