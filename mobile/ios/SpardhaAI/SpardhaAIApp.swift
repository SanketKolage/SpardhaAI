import SwiftUI
import WebKit
import UIKit

private let origin = URL(string: "https://spardhaai-api-pueo.onrender.com")!
private let studyHost = "spardhaai-api-pueo.onrender.com"

enum Destination { case study, external, block }
func destination(_ url: URL, userInitiated: Bool) -> Destination {
    guard url.scheme?.lowercased() == "https", let host = url.host,
          url.user == nil, url.password == nil, url.port == nil || url.port == 443 else { return .block }
    if host.lowercased() == studyHost {
        let p = url.path.isEmpty ? "/" : url.path
        return ["/", "/daily", "/policies", "/static/offline.html"].contains(p) ? .study : .block
    }
    return userInitiated ? .external : .block
}

final class StudyModel: NSObject, ObservableObject, WKNavigationDelegate, WKUIDelegate {
    @Published var status = ""
    @Published var loading = false
    let webView: WKWebView
    private var lastURL = origin
    override init() {
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .default()
        config.defaultWebpagePreferences.allowsContentJavaScript = true
        config.preferences.javaScriptCanOpenWindowsAutomatically = false
        config.applicationNameForUserAgent = "SpardhaAIStudyBeta/1.0"
        if let file = Bundle.main.url(forResource:"phone", withExtension:"css"),
           let css = try? String(contentsOf:file, encoding:.utf8),
           let data = try? JSONEncoder().encode(css), let literal = String(data:data, encoding:.utf8) {
            let js = "if(location.origin==='https://spardhaai-api-pueo.onrender.com'){const s=document.createElement('style');s.textContent=\(literal);document.head.appendChild(s)}"
            config.userContentController.addUserScript(WKUserScript(source:js,injectionTime:.atDocumentEnd,forMainFrameOnly:true))
        }
        webView = WKWebView(frame: .zero, configuration: config)
        super.init()
        webView.navigationDelegate = self
        webView.uiDelegate = self
        webView.allowsBackForwardNavigationGestures = true
        open(path: "/")
    }
    func open(path: String) {
        guard let url = URL(string: path, relativeTo: origin)?.absoluteURL, destination(url,userInitiated:false) == .study else { return }
        lastURL = url
        webView.load(URLRequest(url:url))
    }
    func reload() { webView.load(URLRequest(url:lastURL)) }
    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy)->Void) {
        guard let url = action.request.url else { decisionHandler(.cancel); return }
        if action.targetFrame?.isMainFrame == false { decisionHandler(.cancel); return }
        let d = destination(url,userInitiated:action.navigationType == .linkActivated)
        if d == .study {
            if action.targetFrame == nil { webView.load(action.request); decisionHandler(.cancel); return }
            lastURL=url; decisionHandler(.allow)
        } else {
            decisionHandler(.cancel)
            if d == .external { UIApplication.shared.open(url) }
        }
    }
    func webView(_ webView: WKWebView, didStartProvisionalNavigation navigation: WKNavigation!) {
        loading=true;status=""
    }
    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) { loading=false }
    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        if (error as NSError).code == NSURLErrorCancelled { return };loading=false;status="Connection unavailable. Tap Reload. / इंटरनेट उपलब्ध नाही. पुन्हा प्रयत्न करा."
    }
    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        if (error as NSError).code == NSURLErrorCancelled { return };loading=false;status="Service unavailable. Tap Reload. / सेवा उपलब्ध नाही."
    }
    // Default WebKit certificate validation is retained; no trust override.
}

struct StudyWeb: UIViewRepresentable {
    let model: StudyModel
    func makeUIView(context: Context) -> WKWebView { model.webView }
    func updateUIView(_ webView: WKWebView, context: Context) {}
}

@main
struct SpardhaAIApp: App {
    @StateObject private var model = StudyModel()
    var body: some Scene {
        WindowGroup {
            VStack(spacing: 0) {
                HStack(spacing: 0) {
                    Button { model.open(path:"/") } label: {
                        Label("Study", systemImage:"book").frame(maxWidth:.infinity,minHeight:48)
                    }.accessibilityLabel("Study / अभ्यास")
                    Button { model.open(path:"/daily") } label: {
                        Label("Daily", systemImage:"calendar").frame(maxWidth:.infinity,minHeight:48)
                    }.accessibilityLabel("Daily / दैनिक")
                    Button { model.reload() } label: {
                        Image(systemName:"arrow.clockwise").frame(width:54,height:48)
                    }.accessibilityLabel("Reload / पुन्हा प्रयत्न")
                }
                .font(.subheadline.bold())
                .background(Color(red:0.188,green:0.157,blue:0.502))
                .foregroundColor(.white)
                if model.loading { ProgressView().progressViewStyle(.linear) }
                if !model.status.isEmpty { Text(model.status).font(.footnote).padding() }
                StudyWeb(model:model)
            }
        }
    }
}
