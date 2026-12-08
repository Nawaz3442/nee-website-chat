import Darwin
import Foundation
import FoundationModels

guard SystemLanguageModel.default.isAvailable else { exit(1) }
if CommandLine.arguments.dropFirst().first == "--available" { exit(0) }

struct ChatTurn: Decodable {
    let instructions: String
    let prompt: String
    let temperature: Double
    let maxTokens: Int?
}

do {
    let input = try JSONDecoder().decode(ChatTurn.self, from: FileHandle.standardInput.readDataToEndOfFile())
    let session = LanguageModelSession(instructions: input.instructions)
    let options = GenerationOptions(temperature: input.temperature, maximumResponseTokens: input.maxTokens ?? 384)
    var sent = 0
    for try await snapshot in session.streamResponse(to: input.prompt, options: options) {
        let bytes = snapshot.content.utf8
        if bytes.count > sent {
            FileHandle.standardOutput.write(Data(bytes.dropFirst(sent)))
            sent = bytes.count
        }
    }
} catch LanguageModelSession.GenerationError.exceededContextWindowSize {
    exit(2)
} catch {
    exit(1)
}
