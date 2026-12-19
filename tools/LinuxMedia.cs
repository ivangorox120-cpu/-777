// Local build only. Feed the original importer callbacks to the system FFmpeg binary.
using System.Diagnostics;
using System.Globalization;
namespace Reflux;
internal static class LinuxMedia {
    static Process Run(string[] inputs, string path, string filter, bool stream) {
        var spec = new ProcessStartInfo("/usr/bin/ffmpeg") {
            UseShellExecute=false, RedirectStandardInput=stream, RedirectStandardError=true
        };
        foreach (var s in new string[]{"-nostdin","-hide_banner","-loglevel","error","-y","-threads","2","-filter_threads","1"}) spec.ArgumentList.Add(s);
        foreach (var s in inputs) spec.ArgumentList.Add(s);
        foreach (var s in new string[]{"-map","0:v:0","-an","-sn","-dn","-vf",filter,
             "-c:v","libx264","-preset","veryfast","-threads","2","-bf","0","-crf","17",
             "-maxrate","18000k","-bufsize","24000k","-profile:v","high","-level:v","4.2",
             "-pix_fmt","yuv420p","-colorspace","bt709","-color_primaries","bt709","-color_trc","bt709","-color_range","tv",
             "-movflags","+faststart",path}) spec.ArgumentList.Add(s);
        return Process.Start(spec) ?? throw new IOException("Unable to start ffmpeg");
    }
    static void Finish(Process p, Task<string> errors, string path) {
        if (!p.WaitForExit(360000)) { p.Kill(true); throw new IOException("Video encoder timeout"); }
        var err=errors.GetAwaiter().GetResult();
        if (p.ExitCode!=0 || !File.Exists(path) || new FileInfo(path).Length < 32)
            throw new IOException("Error encoding media: "+err[..Math.Min(err.Length,240)]);
    }
    public static void Encode(Func<int,byte[]> get, int count,int w,int h,double fps,string path) {
        using var p=Run(new []{"-f","rawvideo","-pix_fmt","rgba","-video_size",$"{w}x{h}",
            "-framerate",fps.ToString("R",CultureInfo.InvariantCulture),"-i","pipe:0"},path,
            "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",true);
        var errors=p.StandardError.ReadToEndAsync();
        try {
            using (var stream=p.StandardInput.BaseStream) {
                for (int i=0;i<count;i++) {
                    var src=get(i);
                    if (src.Length!=4*w*h) throw new InvalidDataException("Raw frame length mismatch");
                    stream.Write(src);
                }
            }
            Finish(p,errors,path);
        } finally { if(!p.HasExited) p.Kill(true); }
    }
    public static void Shrink(string src,string path,int height) {
        using var p=Run(new []{"-protocol_whitelist","file","-i",src},path,
           $"scale=w=1920:h={height}:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos:out_color_matrix=bt709:out_range=tv,setsar=1,format=yuv420p",false);
        var errors=p.StandardError.ReadToEndAsync();
        Finish(p,errors,path);
    }
}
