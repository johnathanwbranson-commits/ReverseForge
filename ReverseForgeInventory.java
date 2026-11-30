// ReverseForge: bounded native inventory. No target execution or decompilation.
//@category ReverseForge
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import com.google.gson.Gson;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;

public class ReverseForgeInventory extends GhidraScript {
    private static final int FUNC_CAP=25000, STRING_CAP=30000, EDGE_CAP=150000;
    private final Gson gson=new Gson();
    private PrintWriter out;
    private void emit(String kind, Object... kv) {
        Map<String,Object> m=new LinkedHashMap<>();
        m.put("kind",kind);
        for(int i=0;i<kv.length;i+=2)m.put((String)kv[i],kv[i+1]);
        out.println(gson.toJson(m));
    }
    @Override public void run() throws Exception {
        String[] args=getScriptArgs();
        if(args.length!=1)throw new IllegalArgumentException("Output file required");
        FunctionManager fm=currentProgram.getFunctionManager();
        int nf=0, ns=0, edges=0; boolean fc=false,sc=false,ec=false;
        try(PrintWriter writer=new PrintWriter(Files.newBufferedWriter(Paths.get(args[0]),StandardCharsets.UTF_8))) {
            out=writer;
            emit("meta","name",currentProgram.getName(),"language",currentProgram.getLanguageID().toString(),"image_base",currentProgram.getImageBase().toString());
            FunctionIterator it=fm.getFunctions(true);
            while(it.hasNext()) {
                monitor.checkCancelled();
                if(nf>=FUNC_CAP){fc=true;break;}
                Function f=it.next(); nf++;
                String id=f.getEntryPoint().toString();
                emit("function","id",id,"name",f.getName(),"body_size",f.getBody().getNumAddresses(),"thunk",f.isThunk());
                if(edges<EDGE_CAP) {
                    for(Function c:f.getCalledFunctions(monitor)) {
                        if(edges>=EDGE_CAP){ec=true;break;}
                        emit("call","from",id,"to",c.getEntryPoint().toString(),"name",c.getName(),"external",c.isExternal());
                        edges++;
                    }
                } else ec=true;
                if(nf%500==0){out.flush();println("ReverseForge: "+nf+" procedures indexed");}
            }
            DataIterator data=currentProgram.getListing().getDefinedData(true);
            while(data.hasNext()) {
                monitor.checkCancelled();
                if(ns>=STRING_CAP){sc=true;break;}
                Data item=data.next();
                String type=item.getDataType().getName().toLowerCase(Locale.ROOT);
                if(!type.contains("string")&&!type.contains("unicode"))continue;
                Object v=item.getValue();
                if(!(v instanceof String))continue;
                String s=(String)v;
                if(s.length()<4)continue;
                ns++;
                Set<String> refs=new LinkedHashSet<>();
                ReferenceIterator ri=currentProgram.getReferenceManager().getReferencesTo(item.getAddress());
                boolean truncated=false;int examined=0;
                while(ri.hasNext()) {
                    monitor.checkCancelled();
                    if(examined++>=100){truncated=true;break;}
                    Reference r=ri.next();Function f=fm.getFunctionContaining(r.getFromAddress());
                    if(f!=null)refs.add(f.getEntryPoint().toString());
                }
                emit("string","id",item.getAddress().toString(),"value",s.substring(0,Math.min(s.length(),240)),"refs",refs,"refs_truncated",truncated,"text_truncated",s.length()>240);
            }
            emit("end","functions",nf,"strings",ns,"edges",edges,"function_cap",fc,"string_cap",sc,"edge_cap",ec);
            out.flush();if(out.checkError())throw new IOException("Inventory output failed");
            println("ReverseForge: inventory completed, "+nf+" functions, "+ns+" strings, "+edges+" call relationships");
        }
    }
}
