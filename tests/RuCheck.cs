extern alias upstream;
using Newtonsoft.Json.Linq;
using System.Text;
using System.Reflection;
using Reflux;

// Run upstream TextData.Build with test exports, forwarding writes to the real Ctx.Write.
var output = Path.GetFullPath(args[0]);
var sample = new Ctx { Writer = new upstream::Reflux.Ctx { P = null!, Out = output } };
TextData.Build(sample);
var bytes = File.ReadAllBytes(Path.Combine(output, "Text", "Fixture.json"));
if (bytes.AsSpan().StartsWith(Encoding.UTF8.Preamble)) throw new Exception("Unexpected UTF-8 BOM");
var text = new UTF8Encoding(false, true).GetString(bytes);
var result = JObject.Parse(text);
var langs = result["langs"]!.Values<string>().ToArray();
int idx = Array.IndexOf(langs, "ru");
if (langs.Length != 15 || idx != 2) throw new Exception("Language order changed");
foreach (string key in new[] { "PLAIN", "LOCALIZED", "SOURCE" }) {
    if ((string?)result["rows"]![key]![idx] != Ctx.Line) throw new Exception("Round-trip failed: " + key);
}
var fontPath = args[1];
var original = File.ReadAllBytes(fontPath);
var wrapper = BitConverter.GetBytes(original.Length).Concat(original).Concat(new byte[] {1,2,3}).ToArray();
var method = typeof(upstream::Reflux.FontData).GetMethod("FontFile", BindingFlags.Static | BindingFlags.NonPublic)!;
var ttf = (byte[])method.Invoke(null, new object[] {wrapper})!;
if (!ttf.SequenceEqual(original)) throw new Exception("Font payload mismatch");
sample.Writer.Write("Fonts/Fixture.ttf", ttf);
Console.WriteLine("OK: 15 languages, 3 Russian text cases, UTF-8 without BOM, font bytes");

namespace Reflux {
    public sealed class Ctx {
        public required upstream::Reflux.Ctx Writer {get; init;}
        public const string Line = "Ёж, съешь ещё этих мягких французских булок.\n«Йод» № 7, {0} %s";
        public IEnumerable<string> Packages(string folder) => new[] {folder + "/Fixture.uasset"};
        public void Write(string rel, string text) => Writer.Write(rel, text);
        public void Log(string text) => Console.WriteLine(text);
        public JArray Json(string file) {
            var codes = new[] {"ja","en","ru","ko","fr","it","pl","es","pt-br","de","tr","th","es-419","zh-hant","zh-hans"};
            var rows = new JArray();
            foreach (var key in new[] {"PLAIN","LOCALIZED","SOURCE"}) {
                var cells = new JArray();
                foreach (var code in codes) {
                    if (code != "ru") cells.Add(code);
                    else if (key == "PLAIN") cells.Add(Line);
                    else if (key == "LOCALIZED") cells.Add(new JObject {["LocalizedString"]=Line,["SourceString"]="fallback"});
                    else cells.Add(new JObject {["SourceString"]=Line});
                }
                rows.Add(new JObject {["Key"]=key,["Texts"]=cells});
            }
            return new JArray(new JObject {["Type"]="LocalizeTextData",["Name"]="DA_LocalizeTextData_Fixture",
                ["Properties"]=new JObject {["Languages"]=new JArray(codes), ["LocalizeTexts"]=rows}});
        }
    }
}
