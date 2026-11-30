// Apple Maps (MapKit) walking routes for every ordered building pair.
// Build: swiftc -O walk_routes.swift -o walk_routes
// Run:   ./walk_routes buildings.csv raw_routes.csv   (resumable; rerun to fill gaps)
import MapKit
setbuf(stdout, nil)
struct B { let id: String; let c: CLLocationCoordinate2D }
let inPath = CommandLine.arguments[1], outPath = CommandLine.arguments[2]
let bs: [B] = try! String(contentsOfFile: inPath).split(separator: "\n").dropFirst().map {
  let r = $0.components(separatedBy: ",")
  return B(id: r[0], c: CLLocationCoordinate2D(latitude: Double(r[3])!, longitude: Double(r[4])!))
}
var done = Set<String>()
if let old = try? String(contentsOfFile: outPath) {
  for l in old.split(separator: "\n").dropFirst() { let p = l.components(separatedBy: ","); done.insert(p[0] + ">" + p[1]) }
} else {
  try! "from_id,to_id,distance_m,time_s,start_snap_m,end_snap_m,n_routes\n".write(toFile: outPath, atomically: true, encoding: .utf8)
}
let fh = FileHandle(forWritingAtPath: outPath)!; fh.seekToEndOfFile()
var todo: [(B, B)] = []
for a in bs { for b in bs where a.id != b.id && !done.contains(a.id + ">" + b.id) { todo.append((a, b)) } }
print("pairs to fetch:", todo.count)
func item(_ c: CLLocationCoordinate2D) -> MKMapItem { MKMapItem(placemark: MKPlacemark(coordinate: c)) }
func gap(_ p: MKMapPoint, _ c: CLLocationCoordinate2D) -> Double { p.distance(to: MKMapPoint(c)) }
func go(_ i: Int, _ attempt: Int) {
  if i >= todo.count { print("finished"); exit(0) }
  let (a, b) = todo[i]
  let r = MKDirections.Request()
  r.source = item(a.c); r.destination = item(b.c); r.transportType = .walking; r.requestsAlternateRoutes = false
  MKDirections(request: r).calculate { resp, err in
    var delay = 1.3, nextI = i + 1, nextAttempt = 0
    if let routes = resp?.routes, let x = routes.min(by: { $0.distance < $1.distance }) {
      let n = x.polyline.pointCount, pts = x.polyline.points()
      let s = n > 0 ? gap(pts[0], a.c) : -1, e = n > 0 ? gap(pts[n-1], b.c) : -1
      fh.write(String(format: "%@,%@,%.1f,%.0f,%.1f,%.1f,%d\n", a.id, b.id, x.distance, x.expectedTravelTime, s, e, routes.count).data(using: .utf8)!)
    } else if attempt < 4 {
      print("retry", a.id, b.id, err?.localizedDescription ?? "no route"); delay = 30; nextI = i; nextAttempt = attempt + 1
    } else { print("FAILED", a.id, b.id, err?.localizedDescription ?? "no route") }
    if (i + 1) % 100 == 0 && nextI > i { print("progress", i + 1) }
    DispatchQueue.main.asyncAfter(deadline: .now() + delay) { go(nextI, nextAttempt) }
  }
}
go(0, 0)
RunLoop.main.run()
